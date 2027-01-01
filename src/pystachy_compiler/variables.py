"""Variables component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.builtin_bases import BDEL, BFAMILY_OFF, BITEM, BITER, BSTORE, bborrow, bstorage_join
from src.pystachy_compiler.utils import identity_default, is_union, typed_choice, umembers
import os
from src.pystachy_compiler.coroutines import is_async
from src.pystachy_compiler.analysis import (
    aliases,
    ann_target,
    assigns,
    bind_count,
    chk_names,
    closure_free,
    deleted,
    fresh_container,
    genexp_names,
    genexp_walrus,
    gives_back,
    globals_in,
    inert_table,
    lambda_def,
    lambda_flags,
    local_names,
    nested_defs,
    none_display,
    number_kinds,
    none_sites,
    only_none,
    own_container,
    own_field,
    rebound_after,
    scope_binds,
    shows_items,
    spell_counts,
    stmt_binds,
    typed_default,
    walrus_values,
)
from src.pystachy_compiler.diagnostics import FILES, LINES, MODDUNDERS, Rejoin, dynamic_program, int_lists, where
from src.pystachy_compiler.dynamic import DYN, DYNINT, DYNTESTED, XCMP, boxed_list_items, bytearray_byte, comparison_record_write, comparison_storage_key, dyn_number, number_type, written_bound
from src.pystachy_compiler.frames import Frame, IterArg
from src.pystachy_compiler.ir import Blk, Ins, Val, address_type, label_number, tmpname, one_num
from src.pystachy_compiler.symbols import Closure, FnInfo
from src.pystachy_compiler.names import ENUMCLASSES, local_class, own_name, owner, short
from src.pystachy_compiler.specs import BIG, BIGOPT, BYTEARRAYC, COMPLEXC, HELD, INERT_DECOS, LATE, LATECELL, NONEVAR, NONE_ITEM, OPTTYPES, PYBUILTINS, RANGEC, RANGES, STALE, UNSUPPORTED, is_excname
from src.pystachy_compiler.syntax import NOKIDS, Node, comp_names, made_var, mk, name_targets, starred_target
from src.pystachy_compiler.unions import global_fact
from src.pystachy_compiler.utils import (
    clone,
    elem,
    clsof,
    empty_ann,
    empty_default,
    empty_display,
    holds_no_object,
    is_callable,
    is_const,
    is_clsval,
    is_dict,
    is_fn,
    is_fset,
    is_gen,
    is_kw,
    is_list,
    is_opt,
    is_set,
    is_sopt,
    is_tuple,
    is_vtuple,
    literal,
    lt,
    numeric_identity,
    closure_default_slots,
    same_kind,
    selem,
    targs,
    tname,
    typestr,
    unopt,
)


def gen_global_var(self, g: str, ty: str) -> None:
    # every module-level variable, visible or hidden, is defined here: the garbage
    # collector scans the pointer-typed ones, whose addresses @main hands to pys_init
    self.globs.append(Val(g, ty))
    if lt(ty) == "ptr":
        self.gcroots.append(g)
    elif ty == BIG:
        self.gcroots.append(f"getelementptr inbounds ({lt(ty)}, ptr {g}, i32 0, i32 1)")  # (its Mpz word)

def gen_is_global(self, name: str) -> bool:
    if name in self.ltype or name in self.compvars:
        return False
    return self.modlevel or name in self.gdecl or "$" in name

def gen_unbound_local(self, name: str) -> bool:
    # a local of the function that is not declared yet: one that the function assigns later
    # (which hides the module's variable, function, class or import of that name)
    return name in self.assigned and name not in self.gdecl and name not in self.ltype

def gen_read_ahead(self, name: str) -> None:
    # a read of name where it is such a local, which CPython reads unbound there
    # (UnboundLocalError): an error, as a read before a local's first assignment is
    if self.unbound_local(name):
        self.err(f"local variable '{name}' is read before its first assignment; declare it first ({name}: T)")

def gen_class_ahead(self, name: str) -> None:
    # read_ahead() for a read of class name (C.x, C.m(), isinstance(o, C)), but not while dry()
    # types an expression from further on in the function (lookahead()), where the function may
    # have bound the name by then: the read is checked where it is compiled
    if self.drying == 0:
        self.read_ahead(name)

def gen_no_type(self, name: str) -> None:
    # the error for the empty list or dict of variable name, still without a type where a use
    # needs it (an annotation of it belongs where the container was made, see origin)
    t = self.qtype(name)
    src = name
    while src in self.origin and name not in self.ltype:
        src = self.origin[src]
    if NONE_ITEM in t:
        self.err(f"cannot infer the type of '{short(name)}', a {tname(t)} of None so far: annotate it{self.where_def(src)} ({short(src)}: {'list[T | None]' if is_list(t) else 'dict[K, V | None]'} = ...)")
    self.err(f"cannot infer the type of '{short(name)}', an empty {tname(t)} so far: annotate it{self.where_def(src)} ({short(src)}: {empty_ann(t)})")

def gen_load_name(self, name: str, star: bool = False) -> Val:
    # (star: the copy of a variable that from M import * makes where M's code, still running the
    # import that runs this one, has bound it: Loader's star import, which the error below names)
    if (name in self.nonevars or name in self.noneglobals) and name not in self.ltype:
        return Val("null", "None")
    if "?" in self.qtype(name) and not self.allowq and self.lookahead(name) == "":
        t = self.qtype(name)
        u = self.unfilled(name)
        if u and self.dead and not aliases(self.curfn.node.kids[2], name):
            # only code these argument types leave out fills it, and nothing else gets it to
            # fill: it is always empty here
            self.refine(name, "list[int]" if is_list(t) else "set[int]" if is_set(t) else "dict[int,int]")
            self.guessed[self.curfn.ll] = f"'{name}' of {short(self.curfn.name)}() is always empty for these arguments, and taken as {typestr(self.ltype[name])}: annotate it ({name}: {empty_ann(t)})"
        elif not self.globread(name) or self.copying or "?" in self.early(name):
            if self.never_filled(name, u):
                # nothing fills it, and no read depends on what it would hold: any item type
                # gives what CPython does (and no diagnostic names the type taken)
                self.refine(name, "list[int]" if is_list(t) else "set[int]" if is_set(t) else "dict[int,int]", name not in self.ltype)
            else:
                self.no_type(name)
    if name in self.ltype:
        t = self.ltype[name]
        if t == NONEVAR:
            t = self.none_read(name)
            if t == "None":
                return Val("null", "None")
        if name in self.owned and not self.appending:
            self.mem_store(Val(self.owned[name], "&int"), Val("0", "int"))  # (what reads it may keep it: str_append)
        r = self.mem_load(Val(self.lreg[name], address_type(t))).v
        if (name == self.selfname or (name in self.curfn.nnp and self.may_decline(self.curfn))) and name not in self.compvars:
            # (and, in a comparison method that may return NotImplemented, a parameter whose
            # object is known not to be None, which it may pass on: to super().__eq__(other))
            self.nn[r] = True
        val = Val(r, t)
        if name in self.idbox and numeric_identity(t):
            # (A parameter's slot starts with its companion: null where the caller passed a
            # new number, dyn_id_arg, which its first crossing boxes.)
            if name in self.fn.build.lazyflag and not self.fn.build.scalar_reads:
                self.lazy_resolve(name)  # (a lazy field local's object gets its box: dynamic.py)
            self.dyn_id_read(val, self.idbox[name])
        if name in self.narrowed and (is_opt(t) or is_union(t) or t == "dyn" or t in self.classes) and t != NONEVAR:
            if val.idfrom != "" and t != BIGOPT and (is_opt(t) or is_union(t)):
                # A shared cell's snapshot may fill its adjacent identity cache.
                # Read the checked member from that snapshot: storage proofs need
                # not survive the cache write or another closure reading the cell.
                return self.dyn_unbox(Val(val.idfrom, "dyn"), self.narrowed[name]).identity(val)
            val = self.narrow_val(val, self.narrowed[name])  # known not to be None here, or a member
        if val.t in self.classes and HELD + name in self.narrowed and self.derives(self.narrowed[HELD + name], val.t):
            val.held = self.narrowed[HELD + name]  # (the class of the object an assignment gave it: specs.py's HELD)
        return val
    self.read_ahead(name)
    if name in self.gtypes:
        t = self.gtypes[name]
        if t == NONEVAR:
            t = self.none_global(name)
            if t == "None":
                return Val("null", "None")
        r = self.mem_load(Val(f"@g.{name}", "&" + t)).v
        if is_opt(t) or is_union(t):
            self.wide[self.curfn.ll + r] = True  # (not narrowed, see coerce)
        val = Val(r, t)
        if name in self.gidbox and numeric_identity(t) and self.idhere():
            self.dyn_id_read(val, self.gidbox[name])
        if self.modlevel and len(self.narrowed) > 0:
            return global_fact(self, name, val)  # (a match statement's class pattern narrowed it: unions.py)
        return val
    if name == "__name__":
        return Val(self.sconst("__main__"), "str")
    if name in self.aliases:
        return self.modattr(self.aliases[name])
    if name in self.funcs:
        self.copy_private(name)
        return self.fn_value(name)
    if name in self.classes and self.classes[name].exc != "":
        return self.exc_class_value(name)  # (an exception class: its class object)
    if name in self.classes and self.classes[name].node.line in ENUMCLASSES:
        return self.expr(self.enum_view(name, self.line), "")  # (an enum class: its EnumType object)
    if name in self.classes:
        if self.dyn_policy(self.line) and not self.class_value_static(name, self.curfn.mod, self.line):
            return self.refl_class_value(name)  # (a class box, an Any value: reflection.py)
        return self.class_value(name)  # (an ordinary class: its class object, class_values.py)
    if name in self.fglobals:
        self.err(f"name '{name}' is not defined yet here: a function assigns it, so declare it at module level{self.where_def(name)} first ({short(name)}: T)")
    if name in self.mvars and owner(name) != self.curfn.mod and owner(name) not in self.inited and self.comp[owner(name)] == self.comp[self.curfn.mod]:
        # (see ahead; this module imports that one, as it reads its global: that module imports
        # this one back if both are in one component of the import graph)
        if star:
            self.err(f"'from {owner(name)} import *' while module {owner(name)} is still being imported (a circular import) copies its variable '{short(name)}' where that module has bound it by then, which is not supported where its code binds it later, to a value other than a constant (NAME = literal): import {owner(name)} and read {owner(name)}.{short(name)} in a function that runs after the import")
        self.err(f"'{short(name)}' of module {owner(name)} is read here while that module is still being imported (a circular import), when only its constants (NAME = literal) can be read: read it in a function that runs after the import")
    if name in self.mvars and owner(name) != self.curfn.mod and owner(name) not in self.inited:
        # no cycle: this module imports it later (in a function), so its code is compiled later
        self.err(f"the type of '{short(name)}' of module {owner(name)} is not known here, as this module's code is compiled before that module's code, which it imports later: import {owner(name)} at the top of {self.mfile[self.curfn.mod]}")
    if name in self.mvars:
        src = self.origin.get(name, name)
        self.err(f"the type of '{short(name)}' is not known yet here, before its module's code assigns it: declare it at module level{self.where_def(src)} first ({short(src)}: T)")
    if name in self.unsupported:
        self.err(self.unsupported[name])
    if name in PYBUILTINS and name[0].islower():
        return Val("null", f"fn[b:{name}]")  # (a builtin function, or a class such as int: calling it calls it)
    if is_excname(name):
        return self.exc_class_value(name)  # (a builtin exception class: its class object)
    if name in PYBUILTINS:
        self.err(f"the builtin '{name}' cannot be used as a value (not supported)")
    if name == "__doc__":
        self.err("reading '__doc__' in a class body is not supported (a class's docstring cannot be read)")  # (Loader.qstmts)
    if name in MODDUNDERS.split():
        self.err(f"'{name}' is not supported")  # (a module attribute that CPython defines)
    if name in self.typevars:
        self.err(f"TypeVar '{short(name)}' cannot be used as a value (only annotations may name it)")
    if name in self.taliases:
        self.err(f"type alias '{short(name)}' cannot be used as a value (only annotations may name it)")
    self.err(f"name '{short(name)}' is not defined")
    return Val("", "")

def gen_applies(self, st: Node, top: bool, loc: dict[str, bool]) -> bool:
    # does def st have a decorator that CPython calls on the function: one Pystachy does not
    # leave out, typing's (overload, final, ...) or, at a module's top level (top), another of
    # INERT_DECOS (ffi.extern; staticmethod and the like, which declare_fn rejects there). One
    # named by a variable of the function the def is in (loc) is that variable, not an import
    for x in st.kids[3:]:
        if x.s == "async":
            continue
        if (x.s[: x.s.find(".")] if "." in x.s else x.s) in loc:
            return True
        key = self.imported(x.s) if self.imported(x.s) != "" else x.s
        key = key[9:] if key.startswith("builtins.") else key
        typing = key.startswith("typing.") or key.startswith("typing_extensions.")
        if self.rtmode and top and key in ("_rt.unchecked", "_rt.cold", "_rt.noinline", "_rt.inline"):
            continue  # (runtime mode's own: declare_fn takes it as the function's arithmetic)
        if not typing and not (top and "f" in INERT_DECOS.get(key, "")):
            return True
    return False

def gen_scope_names(self) -> dict[str, bool]:
    # the names local to the function being compiled: its parameters, the variables it binds
    # anywhere, and those it takes from the functions around it
    out: dict[str, bool] = {}
    for nm in self.ltype:
        out[nm] = True
    for nm in self.curfn.params:
        out[nm] = True
    if self.curfn.node.kind == "def":
        local_names(self.curfn.node.kids[2].kids, out)
    return out

def gen_decorate(self, n: Node) -> Val:
    # def n with decorators: CPython evaluates the decorators, from the top (a call, @d(args), runs
    # then), makes the function (its defaults first), and calls each decorator, from the bottom,
    # with what the one below gave; n's name binds the last result. @functools.wraps(wrapped, ...)
    # evaluates its arguments, and its decorator gives the function the wrapped one's names
    # (wrap_names), as CPython's update_wrapper() does
    callees: list[Node] = []
    wraps: list[list[Val]] = []  # (of each decorator, @wraps(...)'s argument values, else none)
    decos = [x for x in n.kids[3:] if x.s != "async"]  # (from the bottom up, as the parser adds them)
    for i in range(len(decos) - 1, -1, -1):
        self.line = decos[i].line
        self.modchk(decos[i])  # (a name that an import in a try statement binds: Loader.qdeco)
        e = self.deco_callee(decos[i], self.curfn.mod)
        if len(decos[i].kids) > 0 and self.lib_fn(e.kids[0], "functools$wraps"):
            vals: list[Val] = []
            for a in e.kids[1:]:
                if a.kind == "starred" or a.kind == "dstar":
                    self.err("wraps() of unpacked arguments is not supported")
                vals.append(self.expr(a.kids[0] if a.kind == "kw" else a, ""))
            wraps.append(vals if len(vals) > 0 else [Val("", "")])
            callees.append(e)
        else:
            wraps.append([])
            callees.append(self.vnode(self.call(e, "")) if len(decos[i].kids) > 0 else e)
    v = self.closure(n)
    if self.modlevel:
        self.def_ann_reads(n)  # (module code's def: after its defaults, before the decorators run)
    for j in range(len(callees) - 1, -1, -1):
        self.line = callees[j].line
        if len(wraps[j]) > 0:
            self.wrap_names(v, callees[j].kids[1:], wraps[j] if wraps[j][0].t != "" else [], "wraps")
        else:
            v = self.call(mk("call", "", callees[j].line, [callees[j], self.vnode(v)]), "")
    return v

def gen_lib_fn(self, e: Node, qual: str) -> bool:
    # does e name lib/'s function qual (functools$wraps), not a local or the function of a module
    # of the program's of that name
    if e.kind != "name" or e.s != qual or e.s in self.ltype or e.s not in self.funcs or self.libdir == "":
        return False
    p = self.libdir + "/" + qual[: qual.find("$")] + ".py"
    return FILES[self.funcs[e.s].node.line // LINES] == (p[2:] if p.startswith("./") else p)  # (as Loader records it)

def gen_fn_names(self, t: str) -> list[str]:
    # [__name__, __qualname__] of a value of type t, a function's, where its type tells them: []
    # where it does not (a Callable value; a method of a class that others derive from, whose
    # __qualname__ the object's class decides)
    if not is_fn(t):
        return []
    fk = t[5:-1]
    if t.startswith("fn[u:"):
        return [fk[fk.find(".") + 1 :], fk]
    if t.startswith("fn[m:"):
        mn = fk[fk.rfind(".") + 1 :]
        cn = fk[: fk.rfind(".")]
        if self.classes[cn].tag > 0:
            return []
        f = self.classes[cn].methods[mn]
        return [f.node.pyname if f.node.pyname != "" else mn, self.qualname(f)]
    if t.startswith("fn[d:"):
        mn = fk[: fk.find(":")]
        return [mn, tname(fk[fk.find(":") + 1 :]) + "." + mn]
    if t.startswith("fn[c:"):
        clo = self.closures[int(fk[: fk.find(":")])]
        if clo.wunknown != "":
            return []
        return [clo.wname, clo.wqual] if clo.wname != "" else [clo.name, clo.qual]
    nm = short(fk) if t.startswith("fn[f:") else fk[fk.rfind(".") + 1 :]
    return [nm, nm]

def gen_wrap_names(self, v: Val, args: list[Node], vals: list[Val], what: str) -> None:
    # functools.wraps(wrapped, assigned, updated) of function v, or update_wrapper(v, wrapped,
    # assigned, updated) (what: its name), args those arguments after v and vals their values,
    # evaluated: v's __name__ and __qualname__ are wrapped's, those of them that assigned names
    # (a tuple or list of str constants, or a module's tuple of them, as WRAPPER_ASSIGNMENTS:
    # module_strs), as CPython's update_wrapper() sets them. Pystachy's functions have none of the
    # other attributes, and a wrapped object without the two leaves v's own, as CPython's
    # getattr() raises AttributeError for them there
    names = ["wrapped", "assigned", "updated"]
    given: list[int] = [-1, -1, -1]  # (the index in args of each)
    off = 1 if what == "update_wrapper" else 0  # (its wrapper, which args leaves out)
    npos = len([a for a in args if a.kind != "kw"])
    if npos > 3:
        self.err(f"{what}() takes from {1 + off} to {3 + off} positional arguments but {npos + off} were given")
    pos = 0
    for i in range(len(args)):
        a = args[i]
        if a.kind == "kw" and a.s == "wrapper" and off == 1:
            self.err("update_wrapper() got multiple values for argument 'wrapper'")
        if a.kind == "kw" and a.s not in names:
            self.err(f"{what}() got an unexpected keyword argument '{a.s}'")
        k = names.index(a.s) if a.kind == "kw" else pos
        if given[k] >= 0:
            self.err(f"{what}() got multiple values for argument '{names[k]}'")
        given[k] = i
        pos += 0 if a.kind == "kw" else 1
    if given[0] < 0:
        self.err(f"{what}() missing 1 required positional argument: 'wrapped'")
    assigned = ["__name__", "__qualname__"]
    if given[1] >= 0:
        an = args[given[1]].kids[0] if args[given[1]].kind == "kw" else args[given[1]]
        if (an.kind == "tuple" or an.kind == "list") and all(x.kind == "str" for x in an.kids):
            assigned = [x.s for x in an.kids]
        elif an.kind == "name" and an.s in self.strtuples and self.globread(an.s):
            assigned = self.strtuples[an.s]
        else:
            self.err(f"{what}()'s assigned is supported as a tuple of str constants, or a module's name that one assignment binds to one (WRAPPER_ASSIGNMENTS): the attributes it names are known as Pystachy compiles")
    if not v.t.startswith("fn[c:"):
        self.err(f"{what}() of {typestr(v.t)} is not supported: of a function a def or lambda makes in a function, or a decorated def, it is")
    fk = v.t[5:-1]
    clo = self.closures[int(fk[: fk.find(":")])]
    w = vals[given[0]]
    if w.t in self.classes and "__name__" not in self.classes[w.t].ftypes and "__qualname__" not in self.classes[w.t].ftypes:
        return
    ns = self.fn_names(w.t)
    if len(ns) == 0:
        clo.wunknown = f"the __name__ and __qualname__ of a function that functools.{what}() gives those of a {typestr(w.t)} are not supported: they are not known as Pystachy compiles"
        return
    clo.wname = ns[0] if "__name__" in assigned else clo.name
    clo.wqual = ns[1] if "__qualname__" in assigned else clo.qual

def gen_deco_callee(self, x: Node, mod: str) -> Node:
    # what decorator x, of module mod, evaluates to the function it calls: its call @d(args), or
    # its dotted name as name and attribute nodes, made once, so that a read flow analysis
    # marks (Node.chk) is the one decorate compiles
    if len(x.kids) > 0:
        return x.kids[0]
    key = f"{mod} {x.line}"
    if key not in self.decoexprs:
        e = mk("name", x.s[: x.s.find(".")] if "." in x.s else x.s, x.line, [])
        for part in x.s.split(".")[1:]:
            e = mk("attr", part, x.line, [e])
        self.decoexprs[key] = e
    return self.decoexprs[key]

def gen_cellvars(self, f: FnInfo, body: list[Node], late: bool = True) -> list[str]:
    # the variables of function f that the defs and lambdas in it take (closure_free): its
    # parameters and the names it binds, but those it declares global or nonlocal; and those that
    # := in a generator expression made a value assigns (genexp_cells), whose closure takes them,
    # and the parameters that such a generator reads late (genexp_late; not without late)
    ds: list[Node] = []
    for st in body:
        nested_defs(st, ds)
    wal = self.genexp_cells(f, body)
    if late:
        wal = wal + self.genexp_late(f, body)
    out: list[str] = []
    if len(ds) == 0 and len(wal) == 0:
        return out
    loc: dict[str, bool] = {}
    for p in f.params:
        loc[p] = True
    decl: dict[str, str] = {}
    scope_binds(body, loc, decl)
    for d in ds:
        free: dict[str, bool] = {}
        closure_free(d if d.kind == "def" else lambda_def(d), free)
        for x in free:
            if x in loc and x not in decl and x not in out:
                out.append(x)
    for x in wal:
        if x in loc and x not in decl and x not in out:
            out.append(x)
    return out

def gen_genexp_cells(self, f: FnInfo, body: list[Node]) -> list[str]:
    # the variables of function f that := in a generator expression of its body assigns, where
    # that expression is a generator made a value that f reads the variable beside: an earlier
    # pass found it (genexp_value's "|:=" fact), so f keeps it in a cell, which the generator's
    # closure assigns when it runs, as CPython's does (#2070)
    found: dict[str, bool] = {}
    for st in body:
        genexp_walrus(st, found)
    if len(found) == 0:
        return []
    own = self.fnkey(f) + "|:="
    return [x for x in found if self.hint(own + x) != ""]

def gen_genexp_late(self, f: FnInfo, body: list[Node]) -> list[str]:
    # the variables of function f, the one being compiled (its parameters, then its locals), that
    # a generator expression of its body, made a value, reads where f may bind them again after
    # the expression: an earlier pass found it (generators.py's late_read, the LATE fact), so f
    # keeps each in a cell, which the generator's closure reads when it runs, as CPython's does
    # (#2265, #2269). Not one that an Any value makes dynamic from f's first store (dyn_widen),
    # which no cell is: the generator takes its value there, as before. Nor one that a later
    # pass found an expression cannot read so (LATEVALUE)
    found: dict[str, bool] = {}
    for st in body:
        genexp_names(st, found)
    if len(found) == 0:
        return []
    own = self.fnkey(f) + LATE
    out = [x for x in f.params if x in found and self.hint(own + x) == LATECELL and not self.dyn_widened(x)]
    return out + [x for x in found if x not in f.params and self.hint(own + x) == LATECELL and not self.dyn_widened(x)]

def gen_qualname(self, f: FnInfo) -> str:
    # f's __qualname__: a method's is Class.name, a closure's outer.<locals>.name
    if f.clo >= 0:
        return self.closures[f.clo].qual
    name = f.node.pyname if f.node.pyname != "" else f.name
    return f"{short(f.cls)}.{name}" if f.cls != "" else short(name)

def gen_closure(self, n: Node) -> Val:
    # def or lambda n inside a function (or a lambda in module code): a new function value. Its
    # env holds the cells of the variables it takes from around it, which the functions around it
    # keep them in (so it reads their values when it runs, and nonlocal assigns them), then the
    # default values that are no constants, which CPython evaluates when the def runs, then the
    # cells of the flags of the names a lambda reads that an import in a try statement binds
    what = "the lambda" if n.kind == "lambda" else f"{n.s}()"
    if n.mchk != "":
        x = n.mchk.split(" ")[0]
        if n.kind == "def" and x == n.s:
            self.err(f"{what} reads its own name, which binds what its decorators give once they have run: not supported in a def inside a function")
        self.err(f"{what} reads '{x}', which may not be assigned yet where it is defined: not supported (a function reads the variables around it when it runs: assign '{x}' before the {'lambda' if n.kind == 'lambda' else 'def'})")
    key = f"{self.curfn.ll} {n.line}:{n.s if n.kind == 'lambda' else 'def ' + n.s}"
    c = self.closures[self.clokeys[key]] if key in self.clokeys else self.new_closure(n, key)
    f = c.f
    dvals: list[Val] = []
    offset = len(c.caps)
    for j in c.defs:
        t = inferred_container_default_type(self, f, j, f.ptypes[j])
        v = self.expr(f.defaults[j], t)
        if t != "" and v.t != t and bstorage_join(self, v.t, t) == t:
            if inferred_container_item(self, f.defaults[j], v.t, elem(t) if is_list(t) else targs(t)[1]):
                raise Rejoin()
        v = self.coerce(v, t) if t != "" else v
        if v.t == "None" and t == "":
            self.err(f"a default value None of a parameter of {what} is not supported here: annotate the parameter ({f.params[j]}: T | None = None)")
        if f.dtypes[j] == "":
            self.set_param(f, "dtypes", j, v.t)
        value = self.coerce(v, f.dtypes[j])
        if self.idhere() and numeric_identity(value.t):
            captured = Val(value.v, value.t).identity(value)
            captured.idfrom = self.dyn_id_box(value).v
            value = captured
        self.set_param(f, "dglob", j, f"&{offset}")
        offset += 2 if value.t == "int+" else 1
        dvals.append(value)
    # The environment mixes defaults and pointers. Each slot is an eight-byte word on every target.
    env = self.rt("pys_alloc", "ptr", [f"i64 {8 * max(len(c.caps) + closure_default_slots(c) + len(c.iflags) + (len(c.defs) if dynamic_program() else 0), 1)}"])
    for i in range(len(c.caps)):
        if c.ctypes[i] != "None":
            x = c.caps[i]
            a = self.maddr('int', env, f'{i}', True)
            self.mstore('%ptr', self.cells[x] if x in self.cells else self.lreg[x], a)
    for j in range(len(dvals)):
        a = self.maddr('int', env, f'{f.dglob[c.defs[j]][1:]}', True)
        self.mstore(dvals[j].t, dvals[j].v, a)
        if self.idhere() and numeric_identity(dvals[j].t):
            b = self.maddr('int', env, f'{len(c.caps) + closure_default_slots(c) + len(c.iflags) + j}', True)
            self.mstore('dyn', dvals[j].idfrom, b)
    for j in range(len(c.iflags)):
        a = self.maddr('int', env, f'{len(c.caps) + closure_default_slots(c) + j}', True)
        self.mstore('%ptr', self.iflag[c.iflags[j]], a)
    self.nn[env] = True
    return Val(env, c.t)

def gen_new_closure(self, n: Node, key: str) -> Closure:
    # the function that def or lambda n compiles to where this function defines it (closure)
    d = n if n.kind == "def" else lambda_def(n)
    outer = self.curfn
    name = (n.pyname if n.pyname != "" else short(n.s)) if n.kind == "def" else "<lambda>"
    qual = name if self.modlevel else self.qualname(outer) + ".<locals>." + name
    idx = len(self.closures)
    # declare_fn erases generic signature annotations. Each enclosing specialization
    # needs the original header, including the lexical TypeVars a later Callable asks for.
    # (its decorators apply to the closure, decorate; an async def keeps the async keyword's node)
    f = self.declare_fn(mk("def", d.s, d.line, [clone(d.kids[0]), clone(d.kids[1]), d.kids[2]] + ([d.kids[3]] if is_async(d) else [])), "")
    for sp in list(f.sentinels) if not self.modlevel else []:
        if not self.globread(f.sentinels[sp]):
            # its default reads a variable of the function around it (a parameter, a local or a
            # cell) spelled as the sentinel, not the module's sentinel: sp is a parameter of its
            # annotated type, as without a sentinel
            f.ptypes[f.params.index(sp)] = f.sentann[sp]
            del f.sentinels[sp]
            del f.sentann[sp]
    f.tvouter = outer
    f.tvars = dict(outer.tvars)
    if outer.cls in self.classes:
        f.tvars.update(self.classes[outer.cls].tvars)
    captured = list(f.tvars)
    scope: FnInfo | None = outer
    while scope is not None:
        captured.extend(scope.tvnames)
        scope = scope.tvouter
    f.tvnames = [name for name in f.tvnames if name not in captured]
    f.ll = f"@c.{idx}"
    f.name = qual
    f.mod = outer.mod
    f.clo = idx
    f.generic = True
    f.ret = f.ret if d.kids[1].kind != "noann" else ""
    # its env is its first parameter, passed as a method's object is (CPython's messages leave it out)
    f.params.insert(0, ".env")
    if len(f.tvparams) > 0:
        f.tvparams.insert(0, mk("param", ".env", n.line, [mk("noann", "", n.line, [])]))
    f.ptypes.insert(0, "env")
    f.defaults.insert(0, mk("noann", "", n.line, []))
    f.dglob.insert(0, "")
    f.dtypes.insert(0, "")
    f.npos += 1
    f.posonly += 1
    if f.vararg >= 0:
        f.vararg += 1
    if f.kwarg >= 0:
        f.kwarg += 1
    c = Closure(f, name, qual)
    # Keep the location's numeric ID in the type: paths can contain type delimiters
    # (including brackets and commas). fn_shown resolves it only for diagnostics.
    c.t = f"fn[c:{idx}:{qual}@{n.line}]"
    self.closures.append(c)
    self.clokeys[key] = idx
    # the variables it takes: those of the function around it (its cells), and those that function
    # takes itself, which its env holds
    mine: dict[str, bool] = {}
    for x in self.closures[outer.clo].caps if outer.clo >= 0 else []:
        mine[x] = True
    free: dict[str, bool] = {}
    closure_free(d, free)
    # (a variable that a del unbinds, in the function around it or in this one, which a nonlocal
    # one may be: CPython's closure would find it unassigned, which nothing checks here)
    dels: dict[str, bool] = {}
    deleted(d.kids[2].kids, dels)
    if not self.modlevel and outer.node.kind == "def":
        deleted(outer.node.kids[2].kids, dels)
    for x in free:
        if x in self.compvars:
            self.err(f"{'the lambda' if n.kind == 'lambda' else name + '()'} reads '{x}', a variable of the comprehension it is in: not supported")
        if x not in self.cells and x not in mine:
            continue  # (a global, a builtin, or a name nothing binds)
        t = ""
        if n.kind == "def" and x == n.s and not self.applies(n, False, self.scope_names()):
            t = c.t  # its own name, assigned once it is made
        elif x in self.nonevars and x not in self.ltype:
            if x in self.assigned and x in self.cells:
                self.err(f"{'the lambda' if n.kind == 'lambda' else name + '()'} reads '{x}', a parameter whose argument is None here, which {short(outer.name)}() assigns: not supported (annotate the parameter)")
            t = "None"
        elif x in self.ltype:
            t = self.ltype[x]
            was = t
            if t == NONEVAR or "?" in t:
                t = self.lookahead(x, True) if "?" in t else t
            if t == NONEVAR or "?" in t or t == "":
                # (an empty container that the nested function fills: its annotation, as for one
                # that nothing fills; None so far: T | None)
                ann = empty_ann(was) if "?" in was and NONE_ITEM not in was else "T | None = None" if was == NONEVAR else "T = ..."
                self.err(f"cannot infer the type of '{x}', which {'the lambda' if n.kind == 'lambda' else name + '()'} reads, where it is defined: annotate it ({x}: {ann})")
        else:
            self.err(f"{'the lambda' if n.kind == 'lambda' else name + '()'} reads '{x}', which is not assigned yet where it is defined: not supported (assign it before)")
        if x in dels and not (n.pyname == "<genexpr>" and x in self.fn.build.delflags):
            # (but a stored generator expression's variable whose cell holds its "is bound" flag,
            # which its reads test: generators.py's unbound_late)
            self.err(f"{'the lambda' if n.kind == 'lambda' else name + '()'} reads '{x}', which del unbinds: not supported")
        c.caps.append(x)
        c.ctypes.append(t)
        if x in self.nlw:
            c.nlw[x] = True
        if x in mine:
            # (a variable of a function further out: whether that one binds it again once the
            # closure it is made in exists, and is a generator)
            oc = self.closures[outer.clo]
            if x in oc.rebound:
                c.rebound[x] = True
            if x in oc.resumed:
                c.resumed[x] = True
        elif outer.node.kind != "def" or rebound_after(outer.node.kids[2].kids, n, x):
            c.rebound[x] = True
            if outer.gen:
                c.resumed[x] = True
    # the defaults that are no constants: the env holds their values, after the cells
    for j in range(1, len(f.params)):
        if not is_const(f.defaults[j]) or (identity_default(f.defaults[j]) and self.idhere()):
            f.dglob[j] = f"&{len(c.caps) + len(c.defs)}"
            c.defs.append(j)
    lf: dict[str, bool] = {}
    if n.kind == "lambda":
        lambda_flags(n.kids[1], True, lf)  # (and its env the cells of their flags, after the defaults)
    for x in lf:
        c.iflags.append(x)
    # its locals that a read may find unassigned (flow_body marked those reads)
    marked: dict[str, bool] = {}
    for st in d.kids[2].kids:
        chk_names(st, marked)
    loc: dict[str, bool] = {}
    decl: dict[str, bool] = {}
    local_names(d.kids[2].kids, loc)
    globals_in(d.kids[2].kids, decl)
    for p in d.kids[0].kids:
        loc[p.s] = True
    for nm in marked:
        if nm in loc and nm not in decl and nm not in c.caps:
            f.uflags[nm] = True
    return c

def gen_fn_value(self, name: str) -> Val:
    # the program's function name as a value: a call through it calls the function, compiled as a
    # call of it by name is (call_value)
    f = self.funcs[name]
    if f.bad != "" and not f.generic:
        self.err(f.bad)  # (a template's is an error where a call needs an instance of it)
    return Val("null", f"fn[f:{name}]")

def gen_none_read(self, name: str) -> str:
    # A local first assigned None: look ahead where possible, otherwise keep a provisional
    # read. A later concrete type restarts compilation, including earlier loop iterations
    # (none_resolve). If no store resolves it, every value that reaches this slot is still None.
    t = self.none_type(name)
    if t != "":
        self.none_resolve(name, t)
        return t
    body = self.curfn.node.kids[2].kids if self.curfn.node.kind == "def" else self.curfn.node.kids
    if only_none(body, name):
        return "None"
    gone: dict[str, bool] = {}
    deleted(body, gone)
    if not self.nonecmp and bind_count(body, name) == 1 and name not in gone and name not in self.nlw and name not in self.curfn.params:
        return "None"
    # Keep this through dry(): like ltype, it may affect retained inference/specializations.
    self.nonepending[self.lreg[name]] = True
    return NONEVAR

def gen_none_resolve(self, name: str, t: str) -> None:
    # All ways a provisional local acquires its payload type come here. Remember the original
    # slot, not the final type of the source name: a later straight-line rebind may reuse that
    # name for another slot. Separate hints preserve local_versions' later rebindings.
    if t != NONEVAR and self.lreg[name] in self.nonepending:
        if self.last_pass() or self.rtmode or name in self.compvars:
            self.err(f"cannot infer the type of '{name}' from None here; annotate it ({name}: T | None)")
        self.newhints[f"none:{self.fnkey(self.curfn)}|{name}"] = t
    if t != NONEVAR:
        self.fn.build.decided[self.lreg[name]] = t  # (the type of its slot, which it took None first in)
        self.fn.build.settle = True
    self.ltype[name] = t


def gen_none_type(self, name: str) -> str:
    # the type of variable name, first assigned None: T | None for the first other value that
    # the code of its function (or module) assigns it, also by unpacking, that can be typed here
    # (as lookahead does); "" if there is none
    body = self.curfn.node.kids[2].kids if self.curfn.node.kind == "def" else self.curfn.node.kids
    if "" not in self.nonesites:
        none_sites(body, self.nonesites)  # (once for the function: each variable asks for its own)
        self.nonesites[""] = []
    found: list[Node] = []
    for st in self.nonesites[name] if name in self.nonesites else []:
        self.none_values(st, name, found)
    for e in found:
        if e.kind != "None" and self.empty_of(e) == "" and self.typed_now(e) and not self.calls_open(e, {}):
            # (typed as where it is assigned, under tests of the optional locals it reads; an empty
            # container, list() and set() as [], shows nothing: below)
            pre = self.narrowed
            self.narrowed = dict(pre)
            for nm in self.ltype:
                self.narrowed[nm] = pre[nm] if nm in pre else unopt(self.ltype[nm])
            t = self.dry(e)
            self.narrowed = pre
            if t != "None" and t != "" and "?" not in t and t != NONEVAR:
                if self.optional(t) == "":
                    self.err(f"'{name}' is assigned None and {typestr(t)}, and None/Optional is only supported for {OPTTYPES}")
                if t == "dyn":
                    self.dyn_none_first(name)  # (where it holds None as a null pointer: dynamic.py)
                return self.optional(t)
    for e in found:
        # (x = None, then x = [] that the fill after it types, where no value of another type does)
        et = self.empty_fill_type(name, self.empty_of(e)) if self.empty_of(e) != "" else ""
        if et != "":
            return self.optional(et)
    return ""

def gen_none_global(self, name: str) -> str:
    # the type of module global name, which only None has been given so far, read here: T |
    # None for the first value of another type that this function's code gives it and that can
    # be typed here (none_type), or its module's code, or else a function that assigns it, which
    # is compiled now if it is no template (as early compiles one); None where no code of the
    # program gives it another value; otherwise a provisional read. If later inference gives
    # it another type, none_global_resolve restarts every earlier reader with that type.
    key = "g:" + name
    t = self.none_type(name)
    if t == "":
        t = self.none_arms(name)
    if t != "":
        self.none_global_resolve(name, t)
        return t
    if key not in self.fieldbusy:
        self.fieldbusy[key] = True  # (the function compiled for its type reads it too)
        if owner(name) in self.inits and self.curfn is not self.inits[owner(name)]:
            fr = self.modframe(owner(name), self.line)
            t = self.none_type(name)
            if t == "":
                t = self.none_arms(name)
            self.restore(fr)
        if t != "" and self.gtypes[name] == NONEVAR:
            self.none_global_resolve(name, t)
        fs = self.global_setters(name)
        for f in fs:
            if self.gtypes[name] != NONEVAR:
                break
            if f.generic or f.bad != "" or f.ll in self.compiled or self.unready(f.node.kids[2], f.mod, {}):
                continue
            self.making.append(f"compiling {f.name if f.cls == '' else f.cls + '.' + f.name}() for the type of '{short(name)}' at {where(self.line)}")
            fr = self.save()
            self.nonecmp = False  # (the read being compiled may be compared with None, not that function's)
            self.modlevel = False
            self.lenient = False
            self.function(f, f.node.kids[2].kids)
            self.restore(fr)
            self.making.pop()
        del self.fieldbusy[key]
        if self.gtypes[name] != NONEVAR:
            return self.gtypes[name]
        body = self.inits[owner(name)].node.kids
        gone: dict[str, bool] = {}
        deleted(body, gone)
        if len(fs) == 0 and (only_none(body, name) or (bind_count(body, name) == 1 and name not in gone)):
            # (None wherever its module's code binds it, or its one binding there, compiled
            # already, gave it a value of type None: x = setup(), as for a local)
            self.nonereads[key] = where(self.line)
            return "None"
    self.noneglobalpending[name] = True
    return NONEVAR

def gen_none_global_resolve(self, name: str, t: str) -> None:
    # Unlike a local's pending slot, this read can belong to any function compiled earlier.
    # Keep its hint separate from union joins, which may override a declaration's type.
    if self.xtry.startswith("narrow:") and self.holds_union(t, []):
        # (a union isinstance(x, (A, B)) narrowed x to would type the global for code outside
        # the attempt, also as a container's items ([x]), whether a store gives it its type or a
        # read's lookahead finds it (if items is None: items = [x]): declined, see narrows)
        self.err(f"'{short(name)}' would take a union that a narrowing made")
    if self.gtypes[name] == NONEVAR and t != NONEVAR and name in self.noneglobalpending:
        if self.last_pass() or self.rtmode:
            self.err(f"cannot infer the type of '{short(name)}' from None here; annotate it{self.where_def(name)} ({short(name)}: T | None = None)")
        self.newhints["none-global:" + name] = t
    self.refine_global(name, t)
    if t != NONEVAR:
        self.decide_global(name, t)

def gen_none_arms(self, name: str) -> str:
    # T | None for an arm of a value (a if c else b, a or b) that the code of this function (or
    # module) assigns variable name, first given None, where none_type cannot type the value as
    # a whole (it reads name: count = 1 if count is None else count + 1): the first arm that can
    # be typed here; "" if there is none
    found: list[Node] = []
    for st in self.nonesites.get(name, []):
        self.none_values(st, name, found)
    for e in found:
        for x in e.kids[1:] if e.kind == "ifexp" else e.kids if e.kind == "boolop" else NOKIDS:
            if x.kind != "None" and not empty_display(x) and self.typed_now(x) and not self.calls_open(x, {}):
                t = self.dry(x)
                if t != "None" and t != "" and "?" not in t and t != NONEVAR and self.optional(t) != "":
                    if t == "dyn":
                        self.dyn_none_first(name)  # (where it holds None as a null pointer: dynamic.py)
                    return self.optional(t)
    return ""

def gen_global_setters(self, name: str) -> list[FnInfo]:
    # the functions and methods (no templates' specializations) that may assign module global
    # name (see sets)
    fs: list[FnInfo] = [f for f in self.funcs.values()]
    for ci in self.classes.values():
        if ci.name not in self.tmpl and ci.origin == "":
            fs.extend([m for m in ci.methods.values() if m.cls == ci.name])
    return [f for f in fs if f.node.kind == "def" and self.sets(f, [name])]

def gen_none_global_store(self, name: str, v: Val) -> str:
    # name = v, of a module global that only None has been given so far: v's type gives it its
    # type from here on, T | None, as a local's first value of another type does
    key = "g:" + name
    if key in self.nonereads:
        self.err(f"'{short(name)}' was read as None at {self.nonereads[key]}, where nothing seemed to give it another value; annotate it{self.where_def(name)} ({short(name)}: T | None = None)")
    if "?" in v.t:
        self.err(f"cannot infer the type of '{short(name)}' from None and an empty container; annotate it{self.where_def(name)} ({short(name)}: T | None = None)")
    if v.t == "dyn":
        self.dyn_none_first(name)  # (the None it holds is a null pointer: dynamic.py)
    t = self.optional(v.t)
    if t == "":
        self.err(f"'{short(name)}' is assigned None and {typestr(v.t)}, and None/Optional is only supported for {OPTTYPES}")
    self.none_global_resolve(name, t)
    return t

def gen_none_values(self, st: Node, name: str, out: list[Node]) -> None:
    # the values that statement st itself (not its blocks: see none_sites) assigns to variable
    # name: of a, b = e the item of e (an index node if e is not a display), of name := v v
    if st.kind == "assign":
        e = st.kids[-1]
        for t in st.kids[:-1]:
            if t.kind == "name" and t.s == name:
                out.append(e)
            elif t.kind == "tuple" or t.kind == "list":
                for i in range(len(t.kids)):
                    if t.kids[i].kind == "name" and t.kids[i].s == name:
                        disp = (e.kind == "tuple" or e.kind == "list") and len(e.kids) == len(t.kids) and len([x for x in e.kids if x.kind == "starred"]) == 0
                        # (after a starred target, the item counted from the end)
                        after = len([x for x in t.kids[:i] if x.kind == "starred"]) > 0
                        at = mk("unary", "-", e.line, [mk("int", str(len(t.kids) - i), e.line, [])]) if after else mk("int", str(i), e.line, [])
                        out.append(e.kids[i] if disp else mk("index", "", e.line, [e, at]))
    for kid in st.kids:
        if kid.kind != "block" and kid.kind != "except":
            walrus_values(kid, name, out)  # (name := v)

def shadowed_builtin(self, name: str) -> str:
    # Only a lookup in the current module searches its builtins. An attribute,
    # a from-import and an unbound function local keep their own errors.
    if "$" in name and not self.copying and owner(name) == self.curfn.mod and name not in self.ltype:
        base = short(name)
        if base in PYBUILTINS and base[0].islower():
            return base
    return ""


def alias_calls(n: Node, target: Node, calls: list[Node], here: bool) -> bool:
    # Every use must be a direct call in the assigning scope. A keyword
    # call, an escape, or a second assignment can need the exact def type.
    if n.kind == "name":
        return n.s != target.s or n is target
    start = 0
    if here and n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == target.s:
        calls.append(n)
        start = 1
    local = here and n.kind not in ["def", "class", "subclass", "lambda", "listcomp", "dictcomp", "setcomp"]
    for i in range(start, len(n.kids)):
        if not alias_calls(n.kids[i], target, calls, local):
            return False
    return True


def inferred_builtin_alias(self, target: Node, source: Node) -> str:
    # A saved builtin (g = len) can use a Callable inferred from its calls.
    # Require one exact argument and result signature for both possible
    # callees. In particular, never coerce a result to the other's type.
    base = shadowed_builtin(self, source.s)
    ft = f"fn[f:{source.s}]" if source.s in self.funcs else self.gtypes.get(source.s, "")
    if base == "" or not ft.startswith("fn[f:") or self.drying > 0:
        return ""
    calls: list[Node] = []
    if self.modlevel:
        if self.globvalues.get(target.s) is not source or target.s in self.globalts:
            return ""
        for m in self.inits.values():
            if not alias_calls(m.node, target, calls, m is self.curfn):
                return ""
    else:
        if self.is_global(target.s) or self.curfn.node.kind != "def":
            return ""
        body = self.curfn.node.kids[2]
        if bind_count(body.kids, target.s) != 1 or not alias_calls(body, target, calls, True):
            return ""
    if not calls:
        return ""
    ps: list[str] = []
    for call in calls:
        # Read no expression ahead of its call. A parameter's declared
        # type is safe here only if the function never rebinds it.
        ts: list[str] = []
        for a in call.kids[1:]:
            if literal(a) or a.kind == "bytes":
                ts.append(self.guess(a, self.curfn))
            elif not self.modlevel and a.kind == "name" and a.s in self.curfn.params and bind_count(self.curfn.node.kids[2].kids, a.s) == 0:
                ts.append(self.ltype.get(a.s, ""))
            else:
                return ""
        if not ts or any(t not in ["str", "bytes", "int", "bool", "float"] for t in ts) or (call is not calls[0] and ts != ps):
            return ""
        ps = ts
    attempt = f"builtin-alias:{self.fnkey(self.curfn)}:{source.line}:{target.s}"
    if self.is_declined(attempt):
        return ""
    previous = self.xtry
    self.xtry = attempt
    try:
        ret = self.adapter_ret(f"fn[b:{base}]", ps)
        t = self.ctype("callable", [ret] + ps)
        shared = targs(t)
        # In a python-int module Callable's int result is promoting. A builtin
        # such as len has a native int result that the adapter can widen to it.
        builtin_result = shared[0] if len(shared) == len(ps) + 1 and shared[1:] == ps else ""
        if ((builtin_result != ret and not (ret == "int" and builtin_result == "int+")) or
                self.adapter_ret(ft, ps) != builtin_result):
            self.err("the builtin and its replacement need different Callable signatures")
        return t
    finally:
        self.xtry = previous


def builtin_or_global(self, n: Node, base: str, bad: str, want: str) -> Val:
    # A saved read remembers the function chosen here. Only adapt to a
    # Callable where that is already the storage or requested type: an
    # inferred def can still be called with its own keyword names.
    name = n.s
    t = f"fn[f:{name}]" if name in self.funcs else self.gtypes[name]
    if is_fn(t) and is_callable(want):
        t = want
    if not is_callable(t) and t != "dyn":
        return Val("", "")
    attempt = f"builtin-value:{self.fnkey(self.curfn)}:{n.line}:{name}:{self.stable(t)}"
    if self.is_declined(attempt):
        return Val("", "")
    previous = self.xtry
    self.xtry = attempt
    try:
        builtin = self.coerce(Val("null", f"fn[b:{base}]"), t)
        bound = self.coerce(self.load_name(name), t)
        return Val(self.select(bad, builtin, bound), t)
    finally:
        self.xtry = previous


def gen_read(self, n: Node, want: str) -> Val:
    # a variable read; if flow analysis found it may be unassigned, check at run time
    name = n.s
    self.gtype(name)
    constant = name in self.intglobals and self.globread(name) and self.gtypes.get(name, "") == "int"
    # The function's own def cannot run before an earlier direct assignment in its module.
    # That proves initialization even if flow conservatively marked an earlier import as
    # a possible call. Module code, foreign reads and functions defined earlier keep checks.
    initialized = constant and not self.modlevel and owner(name) == self.curfn.mod and self.curfn.node.kind == "def" and self.intat[name] < self.curfn.node.line
    if self.curfn.clo >= 0 and name in self.closures[self.curfn.clo].dflags and name in self.fn.build.delflags and name in self.ltype:
        # (a stored generator expression's variable that a del in the function around it may have
        # unbound: its cell's flag, FnBuild.delflags)
        bad = self.scalar('xor', [Val(self.mem_load(Val(self.fn.build.delflags[name], '&bool')).v, 'bool'), Val('true', 'bool')])
        self.guard(bad, f"NameError: cannot access free variable '{name}' where it is not associated with a value in enclosing scope")
    if n.chk and name in self.ltype:
        if name in self.lflag and name not in self.compvars:
            bad = self.scalar('xor', [Val(self.mem_load(Val(self.lflag[name], '&bool')).v, 'bool'), Val('true', 'bool')])
            if n.free:
                self.guard(bad, f"NameError: cannot access free variable '{name}' where it is not associated with a value in enclosing scope")
            else:
                self.guard(bad, f"UnboundLocalError: cannot access local variable '{name}' where it is not associated with a value")
    elif not initialized and (n.chk or self.foreign(name)) and name in self.gflag and (name in self.gtypes or (name in self.funcs and name not in self.ltype)):
        # (a global, or a function whose def statement may not have run yet)
        bad = self.scalar('xor', [Val(self.mem_load(Val(f'@g.{name}.def', '&bool')).v, 'bool'), Val('true', 'bool')])
        base = shadowed_builtin(self, name)
        if base != "":
            chosen = builtin_or_global(self, n, base, bad, want)
            if chosen.t != "":
                return chosen
        self.guard(bad, self.unbound(name, self.copying))
    if constant:
        # Keep a variable read dynamic for frontend rules (tuple index/length), while LLVM
        # folds the identity operation to a literal for opcode dispatch and other arithmetic.
        val = Val(self.scalar('add', [Val(self.intglobals[name], 'int'), Val('0', 'int')]), "int")
        if name in self.gidbox and self.idhere():
            self.dyn_id_read(val, self.gidbox[name])  # (its binding's object, as an Any value: dyn_box)
        return val
    if name not in self.ltype and name not in self.gtypes and name not in self.funcs and name not in self.aliases and name in self.classes:
        self.class_ready(n)  # (a class value is unbound before its class statement runs)
    if STALE + name in self.narrowed and name not in self.narrowed and name in self.ltype:
        return self.cell_stale(n, name)  # (a closure's variable whose test is stale: specs.py's STALE)
    return self.load_name(name, n.pyname == "*")

def gen_cell_stale(self, n: Node, name: str) -> Val:
    # read n of a closure's variable whose test is stale (specs.py's STALE): the function that owns
    # it may have bound it again. Where what reads it (analysis.py's stale_contexts) gives, of the
    # variable's own type, what CPython gives, of the type the narrowed read's would have (a test
    # of it, its text, an optional's operation, which raises CPython's TypeError for None), the read
    # is of that own type; elsewhere it is tested again (cell_recheck), and of the narrowed type
    v = self.load_name(name)
    nt = self.narrowed[STALE + name]
    mode = ""
    nodes = self.fn.build.stalenodes
    for i in range(len(nodes)):
        if mode == "" and nodes[i] is n:
            mode = self.fn.build.stalemodes[i]
    if stale_declared(self, mode, v.t, nt):
        return v
    rechecked = self.cell_recheck(v, nt, name, mode[5:] if mode.startswith("attr:") or mode.startswith("meth:") else "")
    return rechecked if rechecked.t != "" else v


def stale_declared(self, mode: str, t: str, nt: str) -> bool:
    # does a stale read of a variable of type t that a test narrowed to nt give, read in context
    # mode (analysis.py's stale_contexts) at type t, what CPython gives, of the type a read at nt
    # would give: a truth test, its text, a comparison for equality or identity, isinstance(); an
    # optional's arithmetic, ordering, subscript, iteration and attributes, whose operation raises
    # CPython's TypeError or AttributeError for None; and a member that a class and its subclass
    # nt have of one type. Not a dynamic value's in a program that opts in to Any nowhere, which
    # only the narrowed read's operations take
    if mode == "":
        return False
    p = mode.find(":")
    kind = mode if p < 0 else mode[:p]
    arg = "" if p < 0 else mode[p + 1 :]
    if t == DYN:
        if not dynamic_program() or nt == DYNTESTED:
            return False
        return kind == "test" or kind == "fstr" or (kind == "call" and not self.bound(arg))
    if kind == "test" or kind == "fstr":
        return True
    plain = is_opt(t) and not is_union(unopt(t)) and nt == unopt(t)  # (an optional, narrowed by a None test)
    scalar = nt == "int" or nt == BIG or nt == "float" or nt == "str"
    if kind == "call":
        return not self.bound(arg) and (arg != "len" or plain)
    if kind == "cmp":
        ops = arg.split(",")
        if len([o for o in ops if o != "is" and o != "is not" and o != "==" and o != "!="]) == 0:
            return True
        return plain and scalar and len([o for o in ops if o not in ["<", "<=", ">", ">=", "==", "!=", "is", "is not"]]) == 0
    if kind == "arith":
        return plain and scalar
    if kind == "index":
        return plain and (is_list(nt) or is_dict(nt) or is_tuple(nt) or nt == "str")
    if kind == "iter":
        return plain and (is_list(nt) or is_dict(nt) or is_tuple(nt) or is_set(nt) or nt == "str")
    if kind == "attr" or kind == "meth" or kind == "store":
        c = unopt(t)
        if plain and (nt in self.classes or kind != "store"):
            return True
        if c in self.classes and nt in self.classes and c != nt and self.derives(nt, c) and not is_union(c):
            return same_member(self, c, nt, arg, kind)
    return False


def same_member(self, c: str, nt: str, a: str, kind: str) -> bool:
    # does attribute a of an object of class c, which kind ("attr" a read, "meth" a call, "store"
    # an assignment) uses, give what it gives of the object as one of subclass nt, of one type: a
    # field of the same type in both; the same method, or a method nt overrides whose call
    # returns the type both annotate
    ci = self.classes[c]
    ni = self.classes[nt]
    if a in ci.ftypes and a in ni.ftypes:
        return ci.ftypes[a] == ni.ftypes[a]
    if kind == "store" or a not in ci.methods or a not in ni.methods:
        return False
    f = ci.methods[a]
    g = ni.methods[a]
    if f is g:
        return True
    same = kind == "meth" or (f.prop and g.prop)
    return same and f.deco == g.deco and not f.infer and not g.infer and f.node.kids[1].kind != "noann" and g.node.kids[1].kind != "noann" and f.ret == g.ret


def gen_cell_recheck(self, v: Val, nt: str, name: str, attr: str) -> Val:
    # v, a read of closure variable name whose test, which narrowed it to nt, is stale (specs.py's
    # STALE), as of type nt: tested again, a TypeError where the function owning the variable bound
    # it to a value of another type since (docs/language/compatibility.md); where it is the object
    # of attribute attr, CPython's AttributeError for an object without it. Val("", "") where no
    # test of v's type is made here
    t = v.t
    if nt == t:
        return v
    if v.idfrom != "" and t != BIGOPT and (is_opt(t) or is_union(t)):
        # (its box's test, as load_name's narrowed read's)
        box = Val(v.idfrom, "dyn")
        ms = umembers(unopt(nt)) if is_union(unopt(nt)) else [unopt(nt)]
        if is_opt(nt):
            ms.append("None")
        stale_raise(self, self.dyn_test(box, ms), v, nt, name, attr)
        return self.dyn_unbox(box, nt).identity(v)
    ok = stale_test(self, v, nt)
    if ok == "":
        return Val("", "")
    stale_raise(self, ok, v, nt, name, attr)
    return self.narrow_val(v, nt)


def stale_raise(self, ok: str, v: Val, nt: str, name: str, attr: str) -> None:
    # raise where test ok fails, of a stale read v of variable name (cell_recheck)
    if ok == "true":
        return
    if attr != "":
        good = self.label()
        bad = self.label()
        self.cbr(ok, good, bad)
        self.place(bad)
        cls = self.refl_type_attr(self.vnode(v), "__name__")
        self.raise_("AttributeError", self.concat([Val(self.sconst("'"), "str"), cls, Val(self.sconst(f"' object has no attribute '{attr}'"), "str")]).v)
        self.place(good)
        return
    shown = "int" if nt == DYNINT else typestr(nt)
    # (a stored generator expression's variable that a test narrowed where the expression is
    # written: that test, Closure.seed)
    c = self.curfn.clo
    test = "the test where this generator expression was made" if c >= 0 and name in self.closures[c].seed else "this closure's test"
    self.guard(self.scalar("xor", [Val(ok, "bool"), Val("true", "bool")]), f"TypeError: '{short(name)}' is no {shown} here: the function that owns it bound it again after {test}")


def stale_test(self, v: Val, nt: str) -> str:
    # i1: does v, a value of a variable's own type, hold one of the type nt a test narrowed it to
    # (narrow_val's cases), or "" where no test of its type is made here (stale_testable says
    # which, without the code: keep the two alike)
    t = v.t
    m = unopt(t)
    null = Val("null", "None")
    if t == DYN:
        if nt == DYNTESTED:
            return "true"  # (dynamic operations on its box, whatever it holds: dyn_narrowed)
        return self.dyn_test(v, ["int", "bool"] if nt == DYNINT else [nt])
    if nt == "None" and is_opt(t):
        return self.ptr_cmp("==", v, null).v
    if is_opt(t) and not is_union(m):
        ok = self.ptr_cmp("!=", v, null).v
        if nt == m:
            return ok
        if m in self.classes and nt in self.classes and self.classes[m].tag > 0 and self.derives(nt, m):
            l0 = self.cur
            lobj = self.label()
            lend = self.label()
            self.cbr(ok, lobj, lend)
            self.place(lobj)
            hit = class_tag_test(self, v, [nt])
            l1 = self.cur
            self.br(lend)
            self.place(lend)
            ph = Ins("phi", "bool", "")
            self.incoming(ph, "false", l0)
            self.incoming(ph, hit, l1)
            return self.phi(ph)
        return ""
    if is_union(m):
        nm = unopt(nt)
        ms = umembers(nm) if is_union(nm) else [nm]
        if len([x for x in ms if x not in umembers(m)]) > 0:
            return ""
        if is_opt(t) and nm == m:
            return self.ptr_cmp("!=", v, null).v  # (an optional union, narrowed by a None test)
        ok = self.utest(v, ms, is_opt(t) or self.reference_union(t) or self.object_union(t))
        if is_opt(nt) and is_opt(t):
            ok = self.scalar("or", [Val(ok, "bool"), Val(self.ptr_cmp("==", v, null).v, "bool")])
        return ok
    if t in self.classes and self.classes[t].tag > 0:
        ms = umembers(nt) if is_union(nt) else [nt]
        if len([x for x in ms if x not in self.classes or not (self.derives(x, t) or x in self.classes[t].overlaps)]) == 0:
            return class_tag_test(self, v, ms)
    return ""


def gen_stale_testable(self, t: str, nt: str) -> bool:
    # does stale_test make a test of a value of type t, a variable's own, for the type nt that
    # a test narrowed it to (its cases, without the code: a stored generator expression's
    # variable that a test narrowed where the expression is written, generators.py's late_read)
    m = unopt(t)
    if t == DYN:
        return False
    if nt == "None" and is_opt(t):
        return True
    if is_opt(t) and not is_union(m):
        return nt == m or (m in self.classes and nt in self.classes and self.classes[m].tag > 0 and self.derives(nt, m))
    if is_union(m):
        nm = unopt(nt)
        ms = umembers(nm) if is_union(nm) else [nm]
        return len([x for x in ms if x not in umembers(m)]) == 0
    if t in self.classes and self.classes[t].tag > 0:
        ms = umembers(nt) if is_union(nt) else [nt]
        return len([x for x in ms if x not in self.classes or not (self.derives(x, t) or x in self.classes[t].overlaps)]) == 0
    return False


def class_tag_test(self, v: Val, ms: list[str]) -> str:
    # i1: is v's object (not None) of a class that derives from one of classes ms, by its tag
    tag = self.mload("int", v.v)
    ok = "false"
    for c in self.classes.values():
        if c.tag > 0 and len([m for m in ms if self.derives(c.name, m)]) > 0:
            hit = self.num_cmp("==", Val(tag, "int"), Val(str(c.tag), "int")).v
            ok = hit if ok == "false" else self.scalar("or", [Val(ok, "bool"), Val(hit, "bool")])
    return ok

def gen_modchk(self, n: Node) -> None:
    # n reads an import binding, or a module's attribute through it
    # (Node.mchk): where no import has bound the name yet (that one raised, or did not run),
    # CPython finds it unbound, as its flag says (imp_flag). Then each submodule read as its
    # package's attribute, which an import sets once the submodule's code has run to its end: its
    # done flag, which is set from the start of the code and cleared if the code raises
    if n.kind == "attr":
        self.modchk(n.kids[0])  # builtin attributes and calls bypass expr() of their module
    if n.mchk == "":
        return  # (most reads: no list to go through, #1181)
    for c in n.mchk.split(";"):
        p = c.split(" ")
        if p[2] == "E":
            # After a fresh import a bare read would return the module, not
            # the exception. Modules are not first-class values.
            self.guard(self.mload("bool", self.imp_flag(p[0], True)), f"NotImplementedError: module '{p[1]}' cannot be used as a value")
            continue
        if p[2] == "D":
            # (from m import x of function or class x, which a circular import runs while m's code has
            # not run x's def or class statement yet: its flag, which that statement sets, Loader.early_take)
            if p[0] in self.gflag:
                f = self.mfile[owner(p[0])]
                where = os.path.realpath(f) if f.endswith(".py") else "unknown location"
                self.guard(self.scalar('xor', [Val(self.mload('bool', f'@g.{p[0]}.def'), 'bool'), Val('true', 'bool')]), f"ImportError: cannot import name '{p[1]}' from '{owner(p[0])}' ({where})")
            continue
        if p[2] == "C":
            # (a submodule that imports this code's module, read as its package's attribute while
            # its code has started and not ended, as in a circular import: CPython's import has not
            # attached it to its package yet)
            started = Val(self.mem_load(Val(f"@init.{p[0]}$done", "&bool")).v, "bool")
            running = Val(self.scalar("xor", [Val(self.mem_load(Val(self.ended_flag(p[0]), "&bool")).v, "bool"), Val("true", "bool")]), "bool")
            self.guard(self.scalar("and", [started, running]), f"AttributeError: cannot access submodule '{p[1]}' of module '{p[0][: p[0].rfind('.')]}' (most likely due to a circular import)")
            continue
        un = f"NameError: name '{p[1]}' is not defined"
        if p[2] == "A":
            un = f"AttributeError: module '{p[0][: p[0].rfind('.')]}' has no attribute '{p[1]}'"
        elif p[2] == "M":
            un = f"AttributeError: module '{owner(p[0])}' has no attribute '{p[1]}'"
        elif p[2] == "I":
            f = self.mfile[owner(p[0])]
            where = os.path.realpath(f) if f.endswith(".py") else "unknown location"
            un = f"ImportError: cannot import name '{p[1]}' from '{owner(p[0])}' ({where})"
        elif p[2] == "L" and self.curfn.clo >= 0 and self.closures[self.curfn.clo].name == "<lambda>":
            un = f"NameError: cannot access free variable '{p[1]}' where it is not associated with a value in enclosing scope"
        elif p[2] == "L":
            un = f"UnboundLocalError: cannot access local variable '{p[1]}' where it is not associated with a value"
        flag = f"@init.{p[0]}$done" if p[2] == "A" else self.imp_flag(p[0], p[2] == "G" or p[2] == "M" or p[2] == "I")
        bound = self.mem_load(Val(flag, '&bool'))
        caught = ""
        if len(p) > 3 and p[2] == "G":
            # A module attribute inside except ... as: until a new import
            # binds the name this is an attribute of the caught exception.
            for i in range(len(self.exits) - 1, -1, -1):
                x = self.exits[i]
                if x.imported == p[0]:
                    caught = self.excs[x.nexcs].v
                    break
        if caught != "":
            ok = self.label()
            bad = self.label()
            self.cbr(bound.v, ok, bad)
            self.place(bad)
            cls = Val(self.rt("pys_exc_name", "ptr", [f"ptr {caught}"]), "str")
            self.raise_("AttributeError", self.concat([Val(self.sconst("'"), "str"), cls, Val(self.sconst(f"' object has no attribute '{p[3]}'"), "str")]).v)
            self.place(ok)
        else:
            self.guard(self.scalar('xor', [bound, Val('true', 'bool')]), un)

def gen_ended_flag(self, mod: str) -> str:
    # the flag that module mod's code sets where it has run to its end (Gen.endread): False while
    # it runs, and after it raised. ($, which no module name holds, keeps it apart from the
    # initializer of a submodule named ended, @init.<mod>.ended)
    g = f"@init.{mod}$ended"
    if g not in self.impg:
        self.impg[g] = True
        self.global_var(g, "bool")
    return g

def gen_imp_flag(self, x: str, glob: bool) -> str:
    # the flag of name x, which an import in a try statement binds (Loader.import_binds()), set
    # where an import binds it ("bound" nodes): module code's (glob, x qualified) is a global,
    # a function's its slot, or the cell that the lambdas in it that read x share (lambda_flags)
    if glob:
        if x not in self.impg:
            self.impg[x] = True
            self.global_var(f"@g.{x}.imp", "bool")
        return f"@g.{x}.imp"
    if x not in self.iflag:
        self.n += 1
        i = Ins("slot", "bool", x)
        i.k = 1
        i.r = one_num(self.n)
        self.slot(i)
        self.iflag[x] = f"%{x}.def.{self.n}"
    return self.iflag[x]

def gen_foreign(self, name: str) -> bool:
    # another module's global that may be unbound when this code reads it
    return name in self.late and owner(name) != self.curfn.mod

def gen_unbound(self, name: str, imp: bool = False) -> str:
    # what CPython raises for reading name unbound (as M.x from another module, or imp: by
    # from M import x, naming the file of M, as found when compiling)
    s = short(name)
    i = name.rfind("$") + 1
    if "." in name[i:] and name in self.classes and not local_class(name):
        s = name[i : name.find(".", i)]  # (C.N of a nested class, read before C is bound: CPython's error names C)
    if self.foreign(name) and imp:
        f = self.mfile[owner(name)]
        where = os.path.realpath(f) if f.endswith(".py") else "unknown location"
        return f"ImportError: cannot import name '{s}' from '{owner(name)}' ({where})"
    if self.foreign(name):
        return f"AttributeError: module '{owner(name)}' has no attribute '{s}'"
    return f"NameError: name '{s}' is not defined"

def gen_qtype(self, name: str) -> str:
    # the type of variable name here, or ""
    if name in self.ltype:
        return self.ltype[name]
    if name not in self.compvars and (self.is_global(name) or name not in self.assigned):
        return self.gtypes.get(name, "")
    return ""

def gen_rtype(self, name: str) -> str:
    # the type of variable name read here (see gtype), or ""
    return self.gtype(name) if self.globread(name) else self.qtype(name)

def gen_globread(self, name: str) -> bool:
    # does reading name here read a module global
    return name not in self.ltype and name not in self.compvars and name not in self.nonevars and (self.is_global(name) or name not in self.assigned)

def gen_where_def(self, name: str) -> str:
    # " in FILE" for a global of another module than the code being compiled: where a fix-it goes
    return f" in {self.mfile[owner(name)]}" if "$" in name and owner(name) in self.mfile and owner(name) != self.curfn.mod else ""

def gen_gtype(self, name: str) -> str:
    # the type of module global name read here, also where the code that gives it its type
    # has not been compiled yet (see ahead and early), or ""
    if name not in self.gtypes and name in self.mvars and name not in self.noneglobals and not self.copying and self.globread(name) and self.ahead(name) == "":
        self.early(name)
    if name not in self.gtypes and name in self.earlycopies and owner(name) != self.curfn.mod and owner(name) not in self.inited:
        # (a module's copy of another module's constant, from m import K, read while its module
        # is still being imported: typed as that constant is, program.py; declared before
        # gen_read's check that the import has bound it, which a read before then fails)
        self.declare(name, self.earlycopies[name])
    return self.gtypes.get(name, "")

def gen_ahead(self, name: str) -> str:
    # module global name, read by code compiled before its module's code assigns it (a template's
    # function called before that, a function compiled early): its first binding in that code
    # (in the branches that run, see live_blocks) gives it its type now, if it is an annotation,
    # or an assignment (also a, b = ...) whose value can be typed here (its variables have
    # types), or of an empty container that code fills (as lookahead finds it, also through
    # its twins); "" if not. Not for code of another module: that runs while the module is
    # still being imported (a circular import), and when the global is unbound then, CPython's
    # AttributeError says so and names the module's file
    if name in self.gtypes or name in self.busy or owner(name) not in self.inits or owner(name) != self.curfn.mod:
        return self.gtypes.get(name, "")
    self.busy[name] = True
    fr = self.modframe(owner(name), self.line)
    st = self.first_binding(self.inits[owner(name)].node.kids, name)
    if st is None:
        self.restore(fr)
        del self.busy[name]
        return ""
    self.line = st.line
    e = st.kids[-1]
    copying = self.copying
    self.copying = st.s == "from" and self.foreign(e.s)  # (see copying)
    if st.kind == "annassign" and st.kids[0].kind == "name":
        self.new_global(name, self.mapping_ann(self.vtype(st.kids[1]), st.kids[2]) if len(st.kids) == 3 else self.vtype(st.kids[1]))
    elif st.kind == "assign" and assigns(st, name) and self.empty_of(e) != "":
        self.new_global(name, "dict[?,?]" if self.empty_of(e) == "dict" else f"{self.empty_of(e)}[?]")
        self.lookahead(name, True)
    elif st.kind == "assign" and len(st.kids) == 2 and assigns(st, name) and e.kind == "name" and not self.copying and self.globread(e.s) and "?" in self.gtype(e.s):
        # X = Y of such a container (from m import Y): twins (see stmt), typed as above
        self.new_global(name, self.gtypes[e.s])
        self.twin(name, e.s)
        self.lookahead(name, True)
    elif st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "tuple":
        t = self.unpacked(st, name)
        if t != "" and t != "None" and "?" not in t and name not in self.gtypes:
            self.new_global(name, t)
    elif st.kind == "assign" and assigns(st, name) and self.typed_now(e) and not self.calls_open(e, {}):
        t = self.dry(e)
        # (typing e may have typed name: a function it compiled assigns it, and the module's
        # code checks the value's type where it stores it)
        if t != "" and t != "None" and "?" not in t and name not in self.gtypes:
            self.new_global(name, t)
    if self.copying and name not in self.gtypes:
        self.origin[name] = e.s  # (a declaration of it belongs in its module, see load_name)
    self.copying = copying
    self.restore(fr)
    del self.busy[name]
    return self.gtypes.get(name, "")

def gen_unpacked(self, st: Node, name: str) -> str:
    # the type that a, b = ... (assignment st) gives name, one of its targets, if its value can
    # be typed here (see typed_now) and calls no template being compiled (see calls_open); or ""
    t0 = st.kids[0]
    e = st.kids[1]
    i = 0
    while i < len(t0.kids) and not (t0.kids[i].kind == "name" and t0.kids[i].s == name) and not (t0.kids[i].kind == "starred" and t0.kids[i].kids[0].kind == "name" and t0.kids[i].kids[0].s == name):
        i += 1
    if i == len(t0.kids):
        return ""
    s = 0
    while s < len(t0.kids) and t0.kids[s].kind != "starred":
        s += 1
    if (e.kind == "tuple" or e.kind == "list") and len(e.kids) == len(t0.kids) and s == len(t0.kids) and len([x for x in e.kids if x.kind == "starred"]) == 0:
        e = e.kids[i]  # (each item is assigned on its own, see stmt)
        return self.dry(e) if self.typed_now(e) and not self.calls_open(e, {}) else ""
    if not self.typed_now(e) or self.calls_open(e, {}):
        return ""
    t = self.dry(e)
    if is_tuple(t) and s < len(t0.kids):
        # a, *b, c = t: the items before the star, the list of those it takes, those after it
        ts = targs(t)
        if len(ts) < len(t0.kids) - 1:
            return ""
        mid = ts[s : len(ts) - (len(t0.kids) - s - 1)]
        if len(mid) == 0:
            mid = ts  # (none left for it: see star_assign)
        if i == s:
            return self.ctype("list", [mid[0]]) if len(mid) > 0 and all(x == mid[0] for x in mid) else ""
        return ts[i] if i < s else ts[len(ts) - (len(t0.kids) - i)]
    if is_tuple(t):
        return targs(t)[i] if len(targs(t)) == len(t0.kids) else ""
    if i == s:
        return t if is_list(t) else "list[str]" if t == "str" else ""
    return elem(t) if is_list(t) else t if t == "str" else ""

def gen_twin(self, x: str, y: str) -> None:
    # module globals x and y hold the same empty container without a type (x = y): one type,
    # which the first use of either gives (an annotation belongs where y got the container)
    # (and the twins of either: from m2 import Y, where m2 did from m1 import Y)
    a = self.twin_of.get(x, x)
    b = self.twin_of.get(y, y)
    if a != b:
        if len(self.twin_set.get(a, [a])) < len(self.twin_set.get(b, [b])):
            c = a
            a = b
            b = c
        if a not in self.twin_set:
            self.twin_set[a] = [a]
            self.twin_of[a] = a
        for nm in self.twin_set.pop(b, [b]):
            self.twin_of[nm] = a
            self.twin_set[a].append(nm)
        self.origin[x] = y

def gen_twins(self, x: str) -> list[str]:
    # the twins of global x
    return [nm for nm in self.twin_set.get(self.twin_of.get(x, ""), []) if nm != x]

def gen_calls_open(self, n: Node, seen: dict[str, bool]) -> bool:
    # does n call, also through the templates' functions it calls (which a call compiles), a
    # template's function being compiled whose return type is not known yet (as the read that
    # ahead types may be in it)
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s in self.funcs and self.funcs[n.kids[0].s].generic and n.kids[0].s not in seen:
        f = self.funcs[n.kids[0].s]
        seen[n.kids[0].s] = True
        for g in f.insts.values():
            if g.ret == "" or "?" in g.ret:
                return True  # (or whose return type is open, see retval)
        if self.calls_open(f.node.kids[2], seen):
            return True
    for k in n.kids:
        if self.calls_open(k, seen):
            return True
    return False

def gen_modframe(self, mod: str, line: int) -> Frame:
    # compile in the frame of module mod's top-level code from here (at line) to restore(the
    # frame returned)
    fr = self.save()
    self.modlevel = True
    self.lenient = False
    self.enter(self.inits[mod], [])
    self.line = line
    return fr

def gen_modtype(self, e: Node, mod: str) -> str:
    # the type of expression e of module mod's top-level code, compiled here into code that is
    # dropped; "" if a variable it reads has no type yet
    fr = self.modframe(mod, self.line)
    t = self.dry(e) if self.typed_now(e) else ""
    self.restore(fr)
    return t

def gen_early(self, name: str) -> str:
    # module global name, which has no type here or holds an empty container without one,
    # read before the function that shows its type is compiled: a function that assigns the
    # global or fills the container (or the twins of name, see twins) is compiled now
    names = [name] + self.twins(name)
    fs: list[FnInfo] = [f for f in self.funcs.values()]
    for ci in self.classes.values():
        if ci.bad == "" and ci.name not in self.tmpl:
            fs.extend(ci.methods.values())
    for f in fs:
        if name in self.gtypes and "?" not in self.gtypes[name]:
            break
        if f.generic or f.bad != "" or f.ll in self.compiled or not self.sets(f, names) or not self.decides(f, names) or self.unready(f.node.kids[2], f.mod, {}):
            continue
        self.making.append(f"compiling {f.name if f.cls == '' else f.cls + '.' + f.name}() for the type of '{name}' at {where(self.line)}")
        fr = self.save()
        self.modlevel = False
        self.lenient = False
        self.function(f, f.node.kids[2].kids)
        self.restore(fr)
        self.making.pop()
    return self.gtypes.get(name, "")

def gen_unready(self, n: Node, mod: str, seen: dict[str, bool]) -> bool:
    # does n, code of module mod, read a global without a type of another module whose code is
    # not compiled yet, also through the templates' functions it calls (which a call compiles):
    # compiled now (see early), it would seem to read it during a circular import
    if n.kind == "name" and n.s in self.mvars and n.s not in self.gtypes and n.s not in self.noneglobals and owner(n.s) != mod and owner(n.s) not in self.inited:
        return True
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s in self.funcs and self.funcs[n.kids[0].s].generic and n.kids[0].s not in seen:
        f = self.funcs[n.kids[0].s]
        seen[n.kids[0].s] = True
        if self.unready(f.node.kids[2], f.mod, seen):
            return True
    for k in n.kids:
        if self.unready(k, mod, seen):
            return True
    return False

def gen_decides(self, f: FnInfo, names: list[str]) -> bool:
    # does the first fill of the containers names in function f (see fills) show what they
    # hold, so that compiling f now can give them a type: not d[k] = [] or d.setdefault(k, {}),
    # unless the type expected of the call types its empty default (return d.get(k, [])), or a
    # later fill of d[k] shows what the items hold (item_fills)
    self.materialize(f)
    body = f.node.kids[2].kids
    fr = self.save()
    self.modlevel = False
    self.enter(f, body)
    found: list[Node] = []
    for nm in names:
        self.fills(body, nm, found)
    items: list[Node] = []
    if len(found) > 1 and empty_display(found[-1]) and found[0].kind != "omit":
        for nm in names:
            self.item_fills(body, nm, found[-1].kind, items)
    self.restore(fr)
    return len(found) == 0 or not empty_display(found[-1]) or typed_default(body, found[-1], is_list(f.ret) or is_dict(f.ret)) or len(items) > 0

def gen_sets(self, f: FnInfo, names: list[str]) -> bool:
    # does function f assign one of the module globals names, or fill the container it holds
    body = f.node.kids[2].kids
    loc: dict[str, bool] = {}
    decl: dict[str, bool] = {}
    local_names(body, loc)
    globals_in(body, decl)
    for p in f.params:
        loc[p] = True
    if f.pending:
        loc[f.orig.kids[0].kids[0].s] = True  # the unrenamed cls is a class binding, never a global
    for nm in names:
        if (nm not in loc or nm in decl) and shows_items(mk("block", "", 0, body), nm):
            return True
    return False

def gen_first_binding(self, body: list[Node], name: str) -> Node | None:
    # the first statement in body, in order and into the blocks that run (see live_blocks; not
    # into functions and classes), that binds name (for none_ends, not to None)
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        if stmt_binds(st, name) and not (self.whole < 0 and st.kind == "assign" and st.kids[-1].kind == "None"):
            return st
        for kid in self.live_blocks(st):
            r = self.first_binding(kid.kids, name)
            if r is not None:
                return r
    return None

def gen_only_empties(self, body: list[Node], name: str) -> bool:
    # is every binding of name in body (into the blocks that run) an assignment of an empty [],
    # {} or set()
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        v = st.kids[-1] if st.kind == "assign" else st
        empty = len(st.kids) == 2 and st.kids[0].kind == "name" and self.empty_of(v) != ""
        if stmt_binds(st, name) and not empty:
            return False
        for kid in self.live_blocks(st):
            if not self.only_empties(kid.kids, name):
                return False
    return True

def gen_live_blocks(self, st: Node) -> list[Node]:
    # the blocks of statement st that a static test (see static) does not leave out: of an if
    # decided here the branch that runs, of a while loop whose test is false its else block
    # (and the bodies of a try statement's except clauses)
    s = -1 if st.kind != "if" and st.kind != "while" else self.static_now(st.kids[0]) if self.whole == 0 else self.static_whole(st.kids[0], st.line)
    bs: list[Node] = []
    for i in range(len(st.kids)):
        kid = st.kids[i]
        if kid.kind == "block" and not (st.kind == "if" and s >= 0 and i == (2 if s == 1 else 1)) and not (st.kind == "while" and s == 0 and kid.s != "else"):
            bs.append(kid)
        elif kid.kind == "except":
            bs.append(kid.kids[1])
    return bs

def gen_static_now(self, n: Node) -> int:
    # static(n), also in module code compiled before the code that types the globals n reads
    # (see ahead): they get their types first, as where the module's code compiles the test
    if self.modlevel:
        self.type_reads(n)
    return self.static(n)

def gen_static_whole(self, n: Node, line: int) -> int:
    # static_now(n) for the test of the if at line, in code that compiles later (see fills):
    # with the facts that hold there (see static_type)
    if self.modlevel:
        self.type_reads(n)
    here = self.line
    w = self.whole
    self.whole = line
    self.line = line
    self.unsure = False
    s = self.static(n)
    self.whole = w
    self.line = here
    return s

def gen_none_ends(self) -> None:
    # for each parameter whose argument is None, the line of the first statement, in the blocks
    # that may run, that binds it to something else than None (a large number if none does):
    # it is None before. Tests of them are decided by the lines found so far (at first none,
    # each one a line it is None up to at least), until they stay the same
    again = True
    while again:
        again = False
        for p in self.nonevars:
            self.whole = -1  # (live_blocks decides the tests as fills does)
            st = self.first_binding(self.curfn.node.kids[2].kids, p)
            self.whole = 0
            again = again or (st.line if st is not None else 1 << 40) != self.nonevars[p]
            self.nonevars[p] = st.line if st is not None else 1 << 40

def gen_type_reads(self, n: Node) -> None:
    if n.kind == "name":
        self.gtype(n.s)
    for k in n.kids:
        self.type_reads(k)

def gen_empty_of(self, e: Node) -> str:
    # the kind of empty container e makes without a type, "list", "dict" or "set" ([], {},
    # set(), list() and dict() of the builtins), or ""
    if (e.kind == "list" or e.kind == "dict") and len(e.kids) == 0:
        return e.kind
    if e.kind == "call" and len(e.kids) == 1 and e.kids[0].kind == "name" and e.kids[0].s in ["set", "list", "dict"] and not self.bound(e.kids[0].s):
        return e.kids[0].s
    return ""

def gen_empty(self, kind: str, name: str) -> Val:
    # [] or {} assigned to a variable without a type: the first use that shows what it holds
    # gives the variable its type (fill, refine); until then only len() and truth tests read it
    i = self.hole(kind)
    if self.is_global(name):
        self.gkk[name] = self.gkk.get(name, "") + f" {i.k}"
    else:
        self.lkk[name] = self.lkk.get(name, "") + f" {i.k}"
    return Val(tmpname(i.r[0]), i.t)

def gen_tuple_hole(self, t0: Node, i: int, e: Node) -> bool:
    # in a, b = [], set() (targets t0), does e, the i-th item, make an empty container whose type
    # a later use gives it (see empty), as a = [] does: for a variable without a type yet, which
    # no other target names
    x = t0.kids[i]
    if x.kind != "name" or self.empty_of(e) == "" or x.s in self.curfn.rlocals:
        return False
    if len([y for y in t0.kids if y.kind == "name" and y.s == x.s]) != 1:
        return False
    if self.ltype.get(x.s, "") == NONEVAR and not self.is_global(x.s):
        return False  # (None and then an empty container: an error where the item compiles)
    t = self.target_type(x)
    return t == "" or "?" in t

def gen_none_extend(self, name: str) -> None:
    # name, a list of None so far, extended by the items of another list, which keeps them as
    # they are: T | None of an int, float or bool is a box, not its value (see is_sopt)
    if is_sopt(elem(self.qtype(name))):
        self.err(f"cannot infer the type of '{short(name)}', a list of None so far, from the {typestr(unopt(elem(self.qtype(name))))} items of another list, which would need boxes: annotate it ({short(name)}: list[{typestr(unopt(elem(self.qtype(name))))} | None] = ...)")

def gen_refine(self, name: str, t: str, glob: bool = False) -> None:
    # the variable holding an empty list or dict gets the type its first use shows (the module
    # global name if glob), and so do its twins
    cur = self.ltype[name] if name in self.ltype and not glob else self.gtypes.get(name, "")
    if NONE_ITEM in cur:
        # one of None items (none_container): T | None for the T of its first item of another
        # type, of keys of the type it has
        if (is_list(t) and elem(t) == "None") or (is_dict(t) and targs(t)[1] == "None"):
            return  # (another None)
        it = elem(t) if is_list(t) else targs(t)[1] if is_dict(t) else ""
        if it == "dyn":
            # (its None items are null pointers, not boxes of None as an Any value's are: dynamic.py)
            self.err(f"'{short(name)}' holds None items until it is given an Any value here; annotate it ({short(name)}: {'list[Any]' if is_list(cur) else 'dict[' + typestr(targs(cur)[0]) + ', Any]'} = ...)")
        if "?" not in it and it != "" and self.optional(it) == "":
            self.err(f"'{short(name)}' holds None and {typestr(it)}, and None/Optional is only supported for {OPTTYPES}")
        if is_dict(t) and targs(t)[0] != targs(cur)[0] and not self.widens(targs(t)[0], targs(cur)[0]):
            self.err(f"expected {typestr(targs(cur)[0])}, got {typestr(targs(t)[0])}")
        t = self.ctype("list", [self.optional(it)]) if is_list(cur) else self.ctype("dict", [targs(cur)[0], self.optional(it)]) if "?" not in it and it != "" else t
    if "?" in t or "None" in targs(t):
        self.err(f"cannot infer the type of '{name}' from this use; annotate it")
    if is_dict(t):
        t = self.ctype("dict", [self.none_items(targs(t)[0]), targs(t)[1]])  # (d[k, None] = v)
    if is_set(t):
        t = self.ctype("frozenset" if is_fset(t) else "set", [self.none_items(selem(t))])  # (s.add((k, None)))
    toks = ""
    if name in self.ltype and not glob:
        self.ltype[name] = t
        self.fn.build.decided[self.lreg[name]] = t
        self.fn.build.settle = True
        toks = self.lkk.pop(name, "")
        if "?" in self.ret and name in self.qret.get(self.curfn.ll, "").split():
            self.adopt(t)  # the function returned it: so it returns t
    else:
        if self.xtry.startswith("narrow:") and self.holds_union(t, []):
            # (a union isinstance(x, (A, B)) narrowed x to would type the global's items for code
            # outside the attempt: declined, see narrows)
            self.err(f"'{short(name)}' would take a union that a narrowing made")
        for nm in [name] + self.twins(name):
            if nm == name or "?" in self.gtypes[nm]:
                self.refine_global(nm, t)
                self.decide_global(nm, t)
                toks += " " + self.gkk.pop(nm, "")
    if is_dict(t) and self.key_problem(targs(t)[0]) != "":
        self.err(self.key_problem(targs(t)[0]))
    if is_set(t) and self.elem_problem(selem(t)) != "":
        self.err(self.elem_problem(selem(t)))
    for h in toks.split():
        self.decide_hole(int(h), t)
        if is_dict(t) or is_set(t):
            self.key_kind(targs(t)[0] if is_dict(t) else selem(t), is_dict(t))  # (a tuple key's descriptor, a string constant from here on, which lowering prints)

def inferred_field_container_origin(self, n: Node, global_scope: bool = False) -> list[str]:
    # A field has one layout for every instance and its shared class default.
    # Each initializer and assignment checks its own RHS against that layout:
    # a fresh allocation can rebuild on retry, an alias propagates the requirement
    # to its origin, and ordinary coercion rejects an unproved representation.
    if n.kind != "attr":
        return []
    receiver = n.kids[0]
    if global_scope and receiver.kind != "name":
        return []
    t = unopt(self.gtypes.get(receiver.s, "") if global_scope else self.dry(receiver))
    if global_scope and t == "" and receiver.s in self.classes:
        t = "type[" + receiver.s + "]"
    t = clsof(t) if is_clsval(t) else t
    if t not in self.classes or n.s not in self.classes[t].ftypes:
        return []
    root = self.field_root(self.classes[t], n.s)
    if n.s in root.fdefault:
        root = self.field_root(self.cvar_home(root, n.s), n.s)
        if n.s not in root.fdefault:
            return []
    return ["field", self.field_key(root, n.s), "annotated"]


def inferred_container_return(self, n: Node, global_scope: bool) -> tuple[Node, bool]:
    # A transparent helper returns exactly its sole argument or a module binding.
    # Follow that identity, not its result's current type. Calls and argument
    # evaluation stay in the program; this only finds the allocation to retype.
    if n.kind != "call" or len(n.kids) == 0 or n.kids[0].kind != "name":
        return (self.nokey, global_scope)
    name = n.kids[0].s
    typ = self.gtypes.get(name, "") if global_scope else self.ltype.get(name, self.gtypes.get(name, ""))
    f: FnInfo | None = None
    if typ.startswith("fn[c:"):
        f = self.closures[int(typ[5:typ.find(":", 5)])].f
    elif typ.startswith("fn[f:"):
        f = self.funcs.get(typ[5:-1], None)
    elif typ == "":
        f = self.funcs.get(name, None)
    if f is None or f.bad != "" or f.cls != "" or f.gen or f.extern or f.export or f.pyexport or f.deco != "" or f.prop or f.acc != "" or f.vararg >= 0 or f.kwarg >= 0:
        return (self.nokey, global_scope)
    if f.node.kind != "def" or len(f.node.kids) != 3 or f.node.kids[1].kind != "noann":
        return (self.nokey, global_scope)
    body = [s for s in f.node.kids[2].kids if not (s.kind == "expr" and len(s.kids) == 1 and s.kids[0].kind == "str")]
    if len(body) != 1 or body[0].kind != "return" or len(body[0].kids) != 1 or body[0].kids[0].kind != "name":
        return (self.nokey, global_scope)
    returned = body[0].kids[0]
    first = 1 if f.clo >= 0 else 0
    if len(f.params) == first + 1 and returned.s == f.params[first] and f.ptypes[first] == "" and len(n.kids) == 2:
        arg = n.kids[1]
        if arg.kind == "kw" and arg.s == returned.s:
            return (arg.kids[0], global_scope)
        if arg.kind not in ["kw", "starred", "dstar"]:
            return (arg, global_scope)
    if len(f.params) == first and len(n.kids) == 1 and returned.s in self.gtypes:
        if f.clo < 0 or returned.s not in self.closures[f.clo].caps:
            return (returned, True)
    return (self.nokey, global_scope)


def inferred_container_origin(self, n: Node) -> list[str]:
    # A chain of single bindings ending at one display allocation. Every binding,
    # including an annotated alias, must use the allocation's tagged item layout.
    # Retype the entire chain on a fresh inference pass, never an existing typed view.
    seen: list[str] = []
    locations: list[str] = []
    module_scope = False
    while True:
        if n.kind == "call":
            returned = inferred_container_return(self, n, module_scope)
            if returned[0] is self.nokey:
                return []
            n = returned[0]
            module_scope = returned[1]
            continue
        if n.kind != "name":
            break
        name = n.s
        glob = module_scope or (name not in self.ltype and (name in self.gtypes or self.is_global(name)))
        key = ("global:" if glob else "local:") + name
        if key in seen:
            break
        seen.append(key)
        if glob:
            if owner(name) not in self.inits or name in self.constflags:
                return []
            body = self.inits[owner(name)].node.kids
        else:
            if name in self.compvars or name in self.nlw:
                return []
            body = self.curfn.node.kids[2].kids if self.curfn.node.kind == "def" else self.curfn.node.kids
            if name in self.curfn.params:
                # A helper can ask its caller to rebuild a fresh origin. Ordinary
                # constructors also update their checked parameter signature. A
                # default must belong to this function and rebuild before any call.
                f = self.curfn
                if f.storage_callable != "" and f.params.index(name) > 0 and bind_count(body, name) == 0:
                    return ["callable", str(f.params.index(name)), f.storage_callable]
                own_default = f.clo < 0 and not f.generic and not f.inst and self.dflt_fn(f) is f
                ordinary = not (f.extern or f.export or f.pyexport or f.gen) and (f.defaults[f.params.index(name)].kind == "noann" or own_default)
                return ["parameter", name, "inferred"] if f.name not in ["<callable>", "<dispatch>"] and (f.inst or ordinary) and bind_count(body, name) == 0 else []
        annotated = ann_target(body, name)
        if bind_count(body, name) != (2 if annotated else 1):
            return []
        locations.extend(["global" if glob else "local", name, "annotated" if annotated else "inferred"])
        pending = body[:]
        value = self.nokey
        while len(pending) > 0:
            st = pending.pop()
            if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
                continue
            if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s == name:
                value = st.kids[1]
            elif st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name" and st.kids[0].s == name:
                value = st.kids[2]
            for kid in st.kids:
                if kid.kind == "block":
                    pending.extend(kid.kids)
                elif kid.kind == "except":
                    pending.extend(kid.kids[1].kids)
        fresh = value.kind == "list" or value.kind == "dict"
        if value.kind == "call" and len(value.kids) > 0 and value.kids[0].kind == "name" and value.kids[0].s == "list" and not self.bound("list"):
            fresh = True
        if fresh:
            return locations
        n = value
        module_scope = glob  # a module's alias RHS cannot refer to the caller's locals
    field = inferred_field_container_origin(self, n, module_scope)
    if len(field) > 0:
        return locations + field
    return []


def inferred_container_item(self, source: Node, container: str, item: str) -> bool:
    # Keeping a list/dict subclass at a comparison may give shared inferred storage
    # another member of its builtin family. Ask for boxes at the original allocation.
    # Specialized parameters propagate the requirement to their callers; aliases
    # without a single fresh origin keep their fixed layout.
    if self.last_pass() or self.drying > 0 or self.rtmode or not (is_list(container) or is_dict(container)):
        return False
    old = elem(container) if is_list(container) else targs(container)[1]
    members = (umembers(old) if is_union(old) else [old]) + (umembers(item) if is_union(item) else [item])
    bases = [self.bbase(t) if t in self.classes else t for t in members]
    if old == item or not any(t in self.classes for t in members) or len(bases) == 0 or not (is_list(bases[0]) or is_dict(bases[0])) or any(t != bases[0] for t in bases):
        return False
    at = inferred_container_origin(self, source)
    local = len(at) > 0 and all(at[i] == "local" and at[i + 2] == "inferred" for i in range(0, len(at), 3))
    key = "items:" + self.stable(old)
    if old == bases[0] and not local and self.hint(key, "") != BFAMILY_OFF:
        # (storage of the builtin type itself: every container of it holds the whole family
        # from the next pass on, so no alias needs its origin found: declarations.bfamily_item.
        # A chain of the function's own inferred locals is retyped below, in this pass. Where
        # an error declined that family (BFAMILY_OFF, builtin_bases.bfamily_retry), aliases are found below)
        family = [c for c in self.bsubn if c in self.classes and self.bbase(c) == old]
        joined = self.union_type([old] + family)
        if self.hint_has(key) or key in self.newhints or joined.startswith("!") or not is_union(joined):
            return False
        self.newhints[key] = joined
        return True
    if len(at) == 0:
        return False
    other = self.ctype("list", [item]) if is_list(container) else self.ctype("dict", [targs(container)[0], item])
    if at[0] == "callable":
        pending = at[2].startswith("callable-infer:")
        key = at[2] if pending else "callable-items:" + self.stable(at[2])
        signature = "callable[" + ",".join(["None"] + self.curfn.ptypes[1:]) + "]" if pending else at[2]
        types = targs(self.newhints.get(key, signature))
        index = int(at[1])
        joined = bstorage_join(self, types[index], other)
        if joined == "" or joined == types[index]:
            return False
        types[index] = joined
        needed = "callable[" + ",".join(types) + "]" if pending else self.ctype("callable", types)
        if needed == self.hint(key, ""):
            return False
        self.newhints[key] = needed
        return True
    if at[0] == "parameter":
        key = "parameter-items:" + self.fnkey(self.curfn) + "|" + at[1]
        joined = self.join_type(self.newhints.get(key, container), other)
        if joined == "" or joined == container or joined == self.hint(key, ""):
            return False
        # The current body is discarded. Its caller must prove the allocation's
        # origin and request that layout there before any call can use tagged slots.
        self.newhints[key] = joined
        return True
    changed = False
    for i in range(0, len(at), 3):
        key = at[i + 1] if at[i] == "field" else "global:" + at[i + 1] if at[i] == "global" else f"{self.fnkey(self.curfn)}|{at[i + 1]}"
        current = self.hint(key, container)
        if at[i + 2] == "annotated":
            joined = self.join_type(self.newhints.get(key, current), other)
            if joined != "" and joined != current and joined != self.hint(key, ""):
                # The allocation and its aliases are rebuilt together, before any
                # reference can expose items in the earlier untagged layout.
                self.newhints[key] = joined
                self.newhints["container-items:" + key] = "1"
                changed = True
        else:
            was = self.join_at(at[i], at[i + 1], current)
            if self.join_hint(current, other):
                changed = True
            self.join_at(was[0], was[1], was[2])
    return changed


def inferred_container_arguments(self, f: FnInfo, sources: list[Node], values: list[Val], defaults: FnInfo) -> bool:
    # Propagate requirements found while specializing a helper to its actual arguments.
    # This can walk several helper calls; only a proven fresh allocation ends the chain.
    # No parameter annotation changes the representation of an existing argument.
    changed = False
    prefix = "parameter-items:" + self.fnkey(f) + "|"
    for j in range(len(f.params)):
        key = prefix + f.params[j]
        needed = self.newhints.get(key, self.hint(key, ""))
        if needed == "" or values[j].t == needed:
            continue
        if sources[j] is self.nokey and defaults.defaults[j].kind != "noann":
            # A template instance's default belongs to the original definition,
            # not to this particular argument signature. Rebuild its one global
            # or each closure environment before an omitted call reads the slots.
            default_key = "default-items:" + self.fnkey(defaults) + "|" + defaults.params[j]
            current = self.newhints.get(default_key, self.hint(default_key, values[j].t))
            joined = bstorage_join(self, current, needed)
            if joined != "" and joined != self.hint(default_key, ""):
                self.newhints[default_key] = joined
                changed = True
                continue
        item = elem(needed) if is_list(needed) else targs(needed)[1]
        if inferred_container_item(self, sources[j], values[j].t, item):
            changed = True
        else:
            self.err(f"cannot infer shared container storage for parameter '{f.params[j]}': declare {typestr(needed)} at its allocation")
    return changed


def inferred_container_default_type(self, f: FnInfo, j: int, t: str) -> str:
    # Defaults are shared by all instances of a function template and by calls
    # through one closure. Their owner decides the storage before allocation.
    needed = self.hint("default-items:" + self.fnkey(f) + "|" + f.params[j], "")
    if needed == "":
        return t
    actual = self.dry(f.defaults[j]) if t == "" else t
    return needed if bstorage_join(self, actual, needed) == needed else t


def inferred_container_signature(self, f: FnInfo) -> None:
    # A non-specialized constructor/helper can learn that its container parameter
    # needs tagged items. Every caller checks this signature before passing a value.
    # Its own shared defaults rebuild at definition time before callers read them;
    # template instances instead propagate to their original call sites.
    if f.inst or f.generic or f.extern or f.export or f.pyexport or f.gen or f.name in ["<callable>", "<dispatch>"]:
        return
    prefix = "parameter-items:" + self.fnkey(f) + "|"
    for j in range(len(f.params)):
        needed = self.hint(prefix + f.params[j], "")
        if needed != "" and bstorage_join(self, f.ptypes[j], needed) == needed and (f.defaults[j].kind == "noann" or (f.clo < 0 and self.dflt_fn(f) is f)):
            self.set_param(f, "ptypes", j, needed)


def inferred_container_assignment(self, target: Node, source: Node, wanted: str, actual: str) -> bool:
    # All aliases of one allocation need the same item representation. Retype the
    # destination and/or the proven source on a new pass; never cast one slot layout
    # to another. A source without provenance is still rejected by ordinary coercion.
    if wanted == actual:
        return False
    joined = bstorage_join(self, wanted, actual)
    if joined == "":
        return False
    item = elem(joined) if is_list(joined) else targs(joined)[1]
    changed = False
    if wanted != joined and inferred_container_item(self, target, wanted, item):
        changed = True
    if actual != joined and inferred_container_item(self, source, actual, item):
        changed = True
    return changed

def gen_lookahead(self, name: str, ahead: bool = False) -> str:
    # an empty list or dict read before the code that fills it: the first use in this
    # function's source that shows its items (an append, d[k] = v, ...; of name or of a twin
    # of the global name) decides its type now, if the item expression reads only variables
    # whose types are already known here (for ahead, whose read may be in a template's
    # function being compiled, and calls none, see calls_open); "" if there is no such use
    body = self.curfn.node.kids[2].kids if self.curfn.node.kind == "def" else self.curfn.node.kids
    names = [name]
    if self.globread(name):
        for tw in self.twins(name):
            if self.globread(tw):
                names.append(tw)
    found: list[Node] = []
    for nm in names:
        first: list[Node] = []
        self.live = True  # (a fill in a loop over the empty tuple only if no code that runs fills it)
        self.dead = False
        self.fills(body, nm, first)
        self.live = False
        if len(first) == 0 and self.dead:
            self.fills(body, nm, first)
        if len(first) > 0 and (len(found) == 0 or first[0].line < found[0].line):
            found = first
    if len(found) == 0:
        return ""
    t = self.qtype(name)
    e = found[-1]
    if self.empty_of(e) != "":
        # (d[k] = [] shows nothing of what d holds, but a later fill of d[k] may: lookahead_items)
        return self.lookahead_items(body, names, found[0], self.empty_of(e), ahead) if found[0].kind != "omit" and is_dict(t) and NONE_ITEM not in t else ""
    for x in found:
        if not self.typed_now(x) or (ahead and self.calls_open(x, {})):
            return ""
    if found[0].kind == "omit" and not is_list(t) and not is_set(t):
        return ""  # (d += ... or d.extend(...) on a dict: an error where it is compiled)
    if found[0].kind == "omit" and not self.bound("list") and (self.iterator_call(e) or self.is_mapcall(e) or (e.kind == "listcomp" and e.s == "gen")):
        e = mk("call", "", e.line, [mk("name", "list", e.line, []), e])  # (its items, which the fill takes at once)
    it = self.dry(e)
    if found[0].kind == "omit" and found[0].s == "slice" and not is_list(it) and it != "tuple[]" and not self.bound("list"):
        it = self.dry(mk("call", "", e.line, [mk("name", "list", e.line, []), e]))  # (xs[a:b] = v: v's items, as list(v) has them)
    if found[0].kind == "omit" and is_list(t):
        if not is_list(it):
            return ""
        r = it
    elif found[0].kind == "omit" and is_set(t):
        r = self.ctype("set", [self.iter_elem(it)]) if self.iter_elem(it) != "" else ""  # (s.update(xs), s |= t)
        if r == "":
            return ""
    elif is_set(t):
        r = self.ctype("set", [it])
    elif is_list(t):
        r = self.ctype("list", [it])
    else:
        r = self.ctype("dict", [self.dry(found[0]), it])
    if "?" in r or "None" in targs(r):
        return ""
    here = self.line
    self.line = e.line  # (a key type a dict cannot have is the fill's error)
    self.refine(name, r)
    self.line = here
    return r

def gen_never_filled(self, name: str, unfilled: bool) -> bool:
    # is name an empty list, set or dict without a type, in a function or in the main module's
    # code, that only empty displays bind and whose every read is one inert_table allows (which
    # leaves out fills, aliases, returns, closures and passing it on; == and != only with an
    # empty display of its own kind), so that its item type cannot change what the program does.
    # (Where load_name asks, no look-ahead types it. unfilled: what unfilled said of a local,
    # that only empty displays bind it and nothing fills it)
    t = self.qtype(name)
    if NONE_ITEM in t or not (is_list(t) or is_set(t) or is_dict(t)) or name in self.compvars or self.copying:
        return False
    body = self.curfn.node.kids[2] if self.curfn.node.kind == "def" else self.curfn.node
    if self.curfn.node.kind == "def":
        if name not in self.ltype or not unfilled:
            return False
    elif self.curfn.name != "<module>" or self.curfn.mod != "" or name in self.ltype or not self.only_empties(body.kids, name):
        return False
    calls: list[str] = []
    for c in ["print", "len", "str", "repr", "bool"]:
        if not self.bound(c):
            calls.append(c)
    key = " ".join(calls)
    if self.curfn.inertkey != key:
        # (one walk of the body for all its variables, kept with the function: inert_table)
        spelled: dict[str, int] = {}
        spell_counts(body, spelled)
        table: dict[str, str] = {}
        inert_table(body, calls, spelled, table)
        self.curfn.inert = table
        self.curfn.inertkey = key
    if self.curfn.node.kind != "def" and ("globals" in self.curfn.inert or "vars" in self.curfn.inert or "locals" in self.curfn.inert):
        return False  # (module code that may reach its globals by name)
    v = self.curfn.inert.get(name, "")
    return v == "" or v == ("list" if is_list(t) else "dict" if is_dict(t) else "-")

def gen_unfilled(self, name: str) -> bool:
    # is name a local empty list or dict without a type, which no use in its function's source
    # types here (lookahead) and nothing in the function fills or rebinds, so that it is empty
    # wherever it is read? Fills in code the argument types leave out (a loop over the empty
    # tuple, a branch a static test removes) do not count; self.dead tells whether there are any
    if "?" not in self.ltype.get(name, "") or name in self.compvars or self.curfn.node.kind != "def" or self.lookahead(name) != "":
        return False
    found: list[Node] = []
    self.dead = False
    self.live = True
    self.fills(self.curfn.node.kids[2].kids, name, found)
    self.live = False
    return len(found) == 0 and self.only_empties(self.curfn.node.kids[2].kids, name)

def gen_retval(self, e: Node, want: str) -> Val:
    # the value of return e, where the function returns want ("" while a template's function
    # infers it). A template's function returns an empty container that nothing fills (see
    # unfilled) as it is, and each call gives it the type its context expects (typed_empty),
    # unless a use further on (in a loop, a call or another return) gives it a type (adopt)
    contextual = False
    if self.curfn.rctx != "" and (want == "" or "?" in want):
        # Fresh displays can choose the caller's layout before allocating.
        # Their items still infer normally when that layout does not fit.
        kind = self.empty_of(e)
        t = unopt(self.curfn.rctx)
        if kind == "" and e.kind in ["list", "dict"] and self.dyn_policy(e.line) and typed_choice(t, e.kind):
            # (a display of items, in a module that opts in to dynamic Any, where the caller
            # expects one of several typed lists or dicts: the one its items make, as elsewhere,
            # not one of Any values, which none of them takes: typed_choice)
            want = t
        if is_union(t):
            matches = [m for m in umembers(t) if m.startswith((kind if kind != "" else e.kind) + "[")]
            t = matches[0] if len(matches) == 1 else ""
        if e.kind in ["list", "dict", "set", "tuple"] or kind != "":
            if t.startswith((kind if kind != "" else e.kind) + "["):
                hint = self.generic_hint(e, t) if self.curfn.rsoft and kind == "" else t
                if hint != "":
                    want = hint
                    contextual = not self.curfn.rsoft
    q = self.qret.get(self.curfn.ll, "")
    kind = self.empty_of(e) if want == "" or "?" in want else ""
    if kind != "":
        # A fresh empty result has the same open type as an unfilled local.
        # Keep its allocation hole so a later concrete return can type its keys.
        i = self.hole(kind)
        self.qret[self.curfn.ll] = q
        if self.curfn.ll not in self.qholes:
            self.qholes[self.curfn.ll] = []
        self.qholes[self.curfn.ll].append(i.k)
        return Val(tmpname(i.r[0]), i.t)
    known = e.kind == "name" and e.s in q.split() and "?" in self.ltype.get(e.s, "")  # (and still so)
    if e.kind == "name" and (want == "" or "?" in want) and (known or self.unfilled(e.s)):
        self.qret[self.curfn.ll] = q if known else q + " " + e.s
        self.allowq = True
        v = self.read(e)
        self.allowq = False
        return v
    # A direct forwarding call keeps its fresh empty result open until this
    # template's caller supplies a type. Argument evaluation keeps normal contexts.
    return self.expr(e, "?" if e.kind == "call" and (want == "" or "?" in want) else want, contextual, self.curfn.rsoft)

def gen_adopt(self, t: str) -> None:
    # the template's function being compiled, which returned an empty container without a
    # type (see retval), returns t: the containers it returned have that type too
    if self.curfn.ll in self.qused and self.qused[self.curfn.ll] != t:
        self.err(f"cannot infer what {short(self.curfn.name)}() returns: it calls itself before a use shows what the {tname(t)} it returns holds; annotate its return type")
    if self.curfn.ll in self.qroot:
        # it also returns, as t, the open results of those it forwards (qchain): those still
        # being compiled can then return only t
        for g in self.qchain(self.qroot[self.curfn.ll]):
            if g.ll in self.building and g.ll != self.curfn.ll:
                old = self.qused.get(g.ll, t)
                self.qused[g.ll] = t if old == t else "?"
    self.ret = t
    self.curfn.ret = t
    for nm in self.qret[self.curfn.ll].split():
        if "?" in self.ltype[nm]:
            self.refine(nm, t)
    for h in self.qholes.get(self.curfn.ll, []):
        self.decide_hole(h, t)
        if is_dict(t) or is_set(t):
            self.key_kind(targs(t)[0] if is_dict(t) else selem(t), is_dict(t))
    for k in self.qroot:
        # a function that returns this one's open result unchanged (qchain) stores the key
        # layout of what it returns as the call returns (typed_empty), before its own finally
        # blocks run: t's, not the int's an open hole stores
        if k != self.curfn.ll and k in self.qholes:
            for g in self.qchain(self.qroot[k]):
                if g.ll == self.curfn.ll:
                    for h in self.qholes[k]:
                        self.decide_hole(h, t)
                    if is_dict(t) or is_set(t):
                        self.key_kind(targs(t)[0] if is_dict(t) else selem(t), is_dict(t))

def gen_qchain(self, f: FnInfo) -> list[FnInfo]:
    # f, and the functions whose open empty result it returns unchanged, through those it
    # forwards (qroot): a call cycle's, so that what one of them returns, they all do
    out = [f]
    seen = {f.ll: True}
    while out[len(out) - 1].ll in self.qroot and self.qroot[out[len(out) - 1].ll].ll not in seen:
        g = self.qroot[out[len(out) - 1].ll]
        seen[g.ll] = True
        out.append(g)
    return out

def gen_typed_empty(self, v: Val, want: str, f: FnInfo) -> Val:
    # the empty list or dict a template's function f returns (see retval): the type the call's
    # context expects, else list[int] or dict[int, int] (as sum() of an empty list is the int 0),
    # which a type error further on in this function then explains (guessed). A new dict is made
    # by each call, so it gets the key kind of its type here (a dict's second word)
    if want == "?":
        # retval's direct forwarding call: keep the result open, and let a later
        # concrete return fix this call's key layout without changing its callee.
        self.qret[self.curfn.ll] = self.qret.get(self.curfn.ll, "")
        self.qforward[self.curfn.ll] = True
        if (f.ll in self.building or f.ll in self.qroot) and f.ll != self.curfn.ll:
            # the open result of a call cycle's function still being compiled, or of one that
            # returns such a result unchanged, which this one returns: a use of what this one
            # returns uses theirs (qchain, see call_fn)
            if self.curfn.ll in self.qroot and self.qroot[self.curfn.ll].ll != f.ll:
                # it returns the results of two: none of their functions can take a type now
                for g in self.qchain(self.qroot[self.curfn.ll]) + self.qchain(f):
                    self.qused[g.ll] = "?"
            self.qroot[self.curfn.ll] = f
        if is_dict(v.t) or is_set(v.t):
            i = Ins("empty.kind", "", "")
            i.a = [v]
            i.k = len(self.holes)
            self.holes.append("")
            self.holeops.append(i)
            self.holefns.append(self.fn)
            if self.curfn.ll not in self.qholes:
                self.qholes[self.curfn.ll] = []
            self.qholes[self.curfn.ll].append(i.k)
            self.put(i, 1)
        return v
    if is_union(unopt(want)):
        candidates = [m for m in umembers(unopt(want)) if same_kind(m, v.t)]
        if len(candidates) == 1:
            want = candidates[0]  # a fresh empty result has one compatible container layout
    t = want if same_kind(want, v.t) and "?" not in want else "list[int]" if is_list(v.t) else "set[int]" if is_set(v.t) else "dict[int,int]"
    if t != want:
        self.guessed[self.curfn.ll] = f"{short(f.name)}() at line {self.line} returns an empty {tname(t)} taken as {typestr(t)}: give it a type first, as in v: {'list[T]' if is_list(t) else 'set[T]' if is_set(t) else 'dict[K, V]'} = {short(f.name)}()"
    if is_dict(t) or is_set(t):
        self.key_kind(targs(t)[0] if is_dict(t) else selem(t), is_dict(t))
        i = Ins("empty.kind", "", "")
        i.a = [Val(v.v, t)]
        self.put(i, 1)
    self.fn.build.decided[v.v] = t  # (this call's result, which the template's IR leaves open)
    self.fn.build.settle = True
    return Val(v.v, t)

def gen_fills(self, body: list[Node], name: str, found: list[Node]) -> bool:
    # the first statement in body (searched in order, into blocks) that fills variable name:
    # found gets [key or omit, item]. True if body ends in a return, raise, break or continue
    # (also in the branch of an if that the types decide), after which nothing in it runs
    for st in body:
        if len(found) > 0:
            return False
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        k = st.kind
        s = self.static_whole(st.kids[0], st.line) if k == "if" or k == "while" else -1
        if k == "return" or k == "raise" or k == "break" or k == "continue":
            self.fill_calls(st, name, found)
            return True
        if (k == "assign" or k == "augassign") and st.kids[0].kind == "index" and st.kids[0].kids[0].kind == "name" and st.kids[0].kids[0].s == name and k == "assign":
            found.append(st.kids[0].kids[1])
            found.append(st.kids[-1])
        elif k == "assign" and st.kids[0].kind == "slice" and st.kids[0].kids[0].kind == "name" and st.kids[0].kids[0].s == name:
            found.append(mk("omit", "slice", st.line, []))  # (xs[a:b] = ys, as xs.extend(ys))
            found.append(st.kids[-1])
        elif k == "assign" and len(st.kids) == 2 and st.kids[0].kind == "index" and empty_default(st.kids[0].kids[0], name, "dict"):
            # name.setdefault(k, {})[k2] = v: the item is {k2: v} (see default_want)
            found.append(st.kids[0].kids[0].kids[1])
            found.append(mk("dict", "", st.line, [st.kids[0].kids[1], st.kids[1]]))
        elif k == "augassign" and st.kids[0].kind == "name" and st.kids[0].s == name and (st.s == "+" or (st.s == "|" and is_set(self.qtype(name)))):
            found.append(mk("omit", "", st.line, []))  # (xs += ys, s |= t)
            found.append(st.kids[1])
        elif k == "if" and s >= 0:
            # a test that the types decide there: only the branch that runs
            self.dead = self.dead or shows_items(st.kids[2 if s == 1 else 1], name)
            if self.fills(st.kids[1 if s == 1 else 2].kids, name, found):
                return True
        elif (k == "if" or k == "while") and self.unsure and shows_items(st, name):
            # a test that types not known yet may decide: which branch runs is not known
            found.append(mk("lambda", "", st.line, []))  # (which no look-ahead compiles)
        elif (k == "for" and self.live and st.kids[1].kind == "name" and self.qtype(st.kids[1].s) == "tuple[]") or (k == "while" and s == 0):
            # a loop over the empty tuple (*args without extra arguments), or whose test the
            # types make false: only its else block runs
            self.dead = self.dead or shows_items(st.kids[2 if k == "for" else 1], name)
            if st.kids[-1].s == "else":
                self.fills(st.kids[-1].kids, name, found)
        else:
            self.fill_calls(st, name, found)
            for kid in st.kids:
                if kid.kind == "block":
                    self.fills(kid.kids, name, found)
                elif kid.kind == "except":
                    self.fills(kid.kids[1].kids, name, found)
    return False

def gen_fill_calls(self, n: Node, name: str, found: list[Node]) -> None:
    # name.append(v), insert(i, v), extend(xs), setdefault(k, v), get(k, v) anywhere in n
    if len(found) > 0 or n.kind == "block" or n.kind == "listcomp":
        return  # (a comprehension's names are its own)
    if n.kind == "call" and n.kids[0].kind == "attr" and len(n.kids) == (3 if n.kids[0].s == "insert" else 2) and (n.kids[0].s == "append" or n.kids[0].s == "insert") and n.kids[-1].kind != "kw" and empty_default(n.kids[0].kids[0], name, "list"):
        # name.setdefault(k, []).append(v): the item is [v] (see default_want)
        found.append(n.kids[0].kids[0].kids[1])
        found.append(mk("list", "", n.line, [n.kids[-1]]))
        return
    if n.kind == "call" and n.kids[0].kind == "attr" and len(n.kids) == 2 and n.kids[0].s == "add" and n.kids[-1].kind != "kw" and empty_default(n.kids[0].kids[0], name, "set"):
        # name.setdefault(k, set()).add(v): the item is {v}
        found.append(n.kids[0].kids[0].kids[1])
        found.append(mk("set", "", n.line, [n.kids[-1]]))
        return
    if n.kind == "call" and n.kids[0].kind == "attr" and self.fill_receiver(n.kids[0].kids[0], name):
        m = n.kids[0].s
        a = n.kids[1:]
        if (m == "append" and len(a) == 1) or (m == "insert" and len(a) == 2) or (m == "add" and len(a) == 1):
            found.append(mk("int", "0", n.line, []))
            found.append(a[-1])
        elif (m == "extend" and len(a) == 1) or (m == "update" and is_set(self.qtype(name)) and len(a) > 0):
            found.append(mk("omit", "", n.line, []))
            found.append(a[0])  # (s.update(xs, ys): the first one's elements)
        elif (m == "setdefault" or m == "get") and len(a) == 2:
            found.append(a[0])
            found.append(a[1])
        if len(found) > 0 and found[-1].kind == "kw":
            found.pop()
            found.pop()
        return
    s = self.static_whole(n.kids[0], n.line) if n.kind == "ifexp" or n.kind == "boolop" else -1
    if s < 0 and (n.kind == "ifexp" or n.kind == "boolop") and self.unsure and shows_items(n, name):
        found.append(mk("lambda", "", n.line, []))  # (as for an if: see fills)
    for i in range(len(n.kids)):
        # (not the operand of a conditional expression, and or or that the types leave out)
        if s < 0 or not ((n.kind == "ifexp" and i == (2 if s == 1 else 1)) or (n.kind == "boolop" and i == 1 and (s == 1) == (n.s == "or"))):
            self.fill_calls(n.kids[i], name, found)

def gen_fill_receiver(self, r: Node, name: str) -> bool:
    # is r, the object of a method call, variable name: name itself, or an arm of a conditional
    # expression that may give it ((evens if i % 2 == 0 else odds).append(i), whose item fills
    # whichever it gives; not an arm that the types leave out)
    if r.kind == "name":
        return r.s == name
    if r.kind != "ifexp":
        return False
    s = self.static_whole(r.kids[0], r.line)
    return (s != 0 and self.fill_receiver(r.kids[1], name)) or (s != 1 and self.fill_receiver(r.kids[2], name))

def item_of(e: Node, name: str) -> bool:
    # is e an item of variable name, name[k]
    return e.kind == "index" and e.kids[0].kind == "name" and e.kids[0].s == name

def gen_item_fills(self, body: list[Node], name: str, kind: str, found: list[Node]) -> bool:
    # fills for the items of dict name, whose first fill stores an empty container of kind
    # ("list", "dict" or "set") in it (d[k] = []): the first statement in body, searched as
    # fills searches, that shows what such an item holds, a fill of one (d[k].append(v),
    # insert, extend, a set's add and update, d[k][k2] = v, d[k][a:b] = xs, d[k] += xs, d[k] |= s)
    # or a store of a value that is not empty (d[k] = v). found gets [key or omit, item] as
    # fills gives it, the omit "value" for such a store
    for st in body:
        if len(found) > 0:
            return False
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        k = st.kind
        s = self.static_whole(st.kids[0], st.line) if k == "if" or k == "while" else -1
        if k == "return" or k == "raise" or k == "break" or k == "continue":
            self.item_fill_calls(st, name, kind, found)
            return True
        t0 = st.kids[0] if k == "assign" or k == "augassign" else st
        if k == "assign" and len(st.kids) == 2 and item_of(t0, name):
            if self.empty_of(st.kids[1]) == "":
                found.append(mk("omit", "value", st.line, []))
                found.append(st.kids[1])
        elif k == "assign" and len(st.kids) == 2 and t0.kind == "index" and kind == "dict" and item_of(t0.kids[0], name):
            found.append(t0.kids[1])
            found.append(st.kids[1])
        elif k == "assign" and len(st.kids) == 2 and t0.kind == "slice" and kind == "list" and item_of(t0.kids[0], name):
            found.append(mk("omit", "slice", st.line, []))
            found.append(st.kids[1])
        elif k == "augassign" and item_of(t0, name) and ((st.s == "+" and kind == "list") or (st.s == "|" and kind == "set")):
            found.append(mk("omit", "", st.line, []))
            found.append(st.kids[1])
        elif k == "if" and s >= 0:
            if self.item_fills(st.kids[1 if s == 1 else 2].kids, name, kind, found):
                return True
        elif (k == "if" or k == "while") and self.unsure and shows_items(st, name):
            found.append(mk("lambda", "", st.line, []))  # (which no look-ahead compiles: see fills)
        elif (k == "for" and self.live and st.kids[1].kind == "name" and self.qtype(st.kids[1].s) == "tuple[]") or (k == "while" and s == 0):
            if st.kids[-1].s == "else":
                self.item_fills(st.kids[-1].kids, name, kind, found)
        else:
            self.item_fill_calls(st, name, kind, found)
            for kid in st.kids:
                if kid.kind == "block":
                    self.item_fills(kid.kids, name, kind, found)
                elif kid.kind == "except":
                    self.item_fills(kid.kids[1].kids, name, kind, found)
    return False

def gen_item_fill_calls(self, n: Node, name: str, kind: str, found: list[Node]) -> None:
    # the calls in n that fill an item of dict name, of kind (see item_fills): name[k].append(v),
    # insert(i, v) and extend(xs) of a list, add(v) and update(xs) of a set
    if len(found) > 0 or n.kind == "block" or n.kind == "listcomp" or n.kind == "lambda":
        return
    if n.kind == "call" and n.kids[0].kind == "attr" and item_of(n.kids[0].kids[0], name):
        m = n.kids[0].s
        a = n.kids[1:]
        if (kind == "list" and ((m == "append" and len(a) == 1) or (m == "insert" and len(a) == 2))) or (kind == "set" and m == "add" and len(a) == 1):
            found.append(mk("int", "0", n.line, []))
            found.append(a[-1])
        elif (kind == "list" and m == "extend" and len(a) == 1) or (kind == "set" and m == "update" and len(a) == 1):
            found.append(mk("omit", "", n.line, []))
            found.append(a[0])
        if len(found) > 0 and found[-1].kind == "kw":
            found.pop()
            found.pop()
        return
    s = self.static_whole(n.kids[0], n.line) if n.kind == "ifexp" or n.kind == "boolop" else -1
    if s < 0 and (n.kind == "ifexp" or n.kind == "boolop") and self.unsure and shows_items(n, name):
        found.append(mk("lambda", "", n.line, []))
    for i in range(len(n.kids)):
        if s < 0 or not ((n.kind == "ifexp" and i == (2 if s == 1 else 1)) or (n.kind == "boolop" and i == 1 and (s == 1) == (n.s == "or"))):
            self.item_fill_calls(n.kids[i], name, kind, found)

def gen_lookahead_items(self, body: list[Node], names: list[str], key: Node, kind: str, ahead: bool) -> str:
    # lookahead() for dict names[0], whose first fill stores an empty container of kind under
    # key (d[k] = [], or d.setdefault(k, [])): the first use that shows what the items hold
    # (item_fills) types it, dict[K, list[T]] and the like, as lookahead does; "" if none does
    found: list[Node] = []
    for nm in names:
        first: list[Node] = []
        self.live = True
        self.dead = False
        self.item_fills(body, nm, kind, first)
        self.live = False
        if len(first) > 0 and (len(found) == 0 or first[0].line < found[0].line):
            found = first
    if len(found) == 0:
        return ""
    for x in [key] + found:
        if not self.typed_now(x) or (ahead and self.calls_open(x, {})):
            return ""
    e = found[-1]
    it = self.dry(e)
    vt = ""
    if found[0].kind == "omit" and found[0].s == "value":
        vt = it  # (d[k] = v)
    elif found[0].kind == "omit" and kind == "list":
        vt = it if is_list(it) else ""  # (d[k].extend(xs), d[k] += xs, d[k][a:b] = xs of a list)
    elif found[0].kind == "omit":
        vt = self.ctype("set", [self.iter_elem(it)]) if self.iter_elem(it) != "" else ""  # (d[k].update(xs), d[k] |= s)
    elif kind == "dict":
        vt = self.ctype("dict", [self.dry(found[0]), it])
    else:
        vt = self.ctype(kind, [it])
    if vt == "" or not vt.startswith(kind + "[") or "?" in vt or "None" in targs(vt):
        return ""
    r = self.ctype("dict", [self.dry(key), vt])
    if "?" in r or "None" in targs(r):
        return ""
    here = self.line
    self.line = e.line  # (a key type a dict cannot have is the fill's error)
    self.refine(names[0], r)
    self.line = here
    return r

def gen_empty_default_typed(self, f: Node, args: list[Node], want: str) -> bool:
    # for d.setdefault(k, []) or d.get(k, []) (f its attribute, args its arguments, want its
    # expected type), d a dict without a type yet: does a later fill of d[k] type d now
    # (lookahead_items), so that the call compiles as the typed dict's, its default as an item
    if (f.s != "setdefault" and f.s != "get") or len(args) != 2 or args[1].kind == "kw" or self.empty_of(args[1]) == "" or (want != "" and "?" not in want):
        return False
    return is_dict(self.rtype(f.kids[0].s)) and self.lookahead(f.kids[0].s) != ""

def gen_empty_fill_type(self, name: str, kind: str) -> str:
    # the type of the empty container of kind ("list", "dict" or "set") that variable name, which
    # only None has held so far, is given (x = None, then x = []): what the first fill of name in
    # this function's source shows (append, insert, add, x[k] = v, extend, x += xs, a dict's
    # update), as lookahead finds it, where the code the fill reads has its types here; "" if
    # there is none
    body = self.curfn.node.kids[2].kids if self.curfn.node.kind == "def" else self.curfn.node.kids
    found: list[Node] = []
    self.live = True
    self.dead = False
    self.fills(body, name, found)
    self.live = False
    if len(found) < 2:
        return ""
    for x in found:
        if not self.typed_now(x) or self.calls_open(x, {}):
            return ""
    e = found[-1]
    if self.empty_of(e) != "" or e.kind == "None":
        return ""
    it = self.dry(e)
    r = ""
    if found[0].kind == "omit":
        r = it if kind == "list" and is_list(it) else ""
    elif kind == "dict":
        r = self.ctype("dict", [self.dry(found[0]), it])
    else:
        r = self.ctype(kind, [it])
    if r == "" or "?" in r or "None" in targs(r) or self.optional(r) == "":
        return ""
    return r

def gen_none_field_empty(self, x: Node, kind: str) -> str:
    # o.name = [] (an empty container of kind) on field name of o's class, which only None has
    # held so far (self.items = None in __init__, then if self.items is None: self.items = [] and
    # self.items.append(v)): what the first fill of o.name in this function's source shows, as
    # field_lookahead finds it, where the code it reads has its types here; "" if there is none.
    # The field then holds T | None, as for its annotation
    o = x.kids[0]
    if o.kind != "name" or self.curfn.node.kind != "def" or "?" in self.rtype(o.s) or self.rtype(o.s) == "":
        return ""
    c = unopt(self.rtype(o.s))
    if c not in self.classes or self.classes[c].ftypes.get(x.s, "") != NONEVAR:
        return ""
    sites: list[Node] = []
    self.field_fills(self.curfn.node.kids[2].kids, x.s, sites)
    for i in range(0, len(sites), 2):
        s = sites[i]
        v = sites[i + 1]
        f = s.kids[0] if s.kind == "index" else s.kids[0].kids[0]
        if f.kids[0].kind != "name" or f.kids[0].s != o.s:
            continue  # (a fill of another object's field)
        if v.kind == "lambda" or v.kind == "None" or self.empty_of(v) != "" or not self.typed_now(v) or self.calls_open(v, {}):
            return ""
        if s.kind == "index" and (not self.typed_now(s.kids[1]) or self.calls_open(s.kids[1], {})):
            return ""
        m = "set" if s.kind == "index" else s.kids[0].s
        vt = self.dry(v)
        t = ""
        if kind == "list" and (m == "append" or m == "insert"):
            t = self.ctype("list", [vt])
        elif kind == "list" and m == "extend" and is_list(vt):
            t = vt
        elif kind == "dict" and m == "set":
            t = self.ctype("dict", [self.dry(s.kids[1]), vt])
        elif kind == "set" and m == "add":
            t = self.ctype("set", [vt])
        if t == "" or "?" in t or "None" in targs(t) or self.optional(t) == "":
            return ""
        return t
    return ""

def gen_items_remedy(self, target: Node, container: str, vt: str) -> bool:
    # the error for a value of type vt stored into container, a list (an item) or a dict (a
    # value), whose items have another of the scalar types int, float and str, which no
    # conversion takes: one that names their union, to annotate the container target names (a
    # variable, or o.name of an object's field) with. Nothing where the store may succeed, or
    # where target's own type is not container (a class deriving from list, which such an
    # annotation would not take). True where a join drops the store instead (items_join_wanted)
    if items_join_wanted(self, target, container, vt):
        return True
    it = elem(container) if is_list(container) else targs(container)[1] if is_dict(container) else ""
    scalars = ["int", "float", "str"]
    if it not in scalars or vt not in scalars or it == vt or self.widens(vt, it) or self.converts(vt, it) or self.boxes(vt, it):
        return False
    if self.joinkind != "" or self.drying > 0 or self.curfn.ll in self.guessed:
        return False  # (a store a join may widen, coerce's join_hint; one dry() types; or a container whose type is a guess, which coerce's error names)
    if target.kind == "name" and target.s in self.curfn.params:
        return False  # (a parameter's type is its argument's or its annotation's: coerce's error, as before)
    ot = self.qtype(target.kids[0].s) if target.kind == "attr" and target.kids[0].kind == "name" else ""
    if target.kind == "name" and self.qtype(target.s) == container and self.own_binding(target.s):
        label = short(target.s)
        at = label
    elif ot in self.classes and self.classes[ot].ftypes.get(target.s, "") == container and self.own_field_stores(target.s):
        label = target.kids[0].s + "." + target.s
        at = "self." + target.s  # (the field, annotated where a method assigns it)
    else:
        return False  # (an object of a class deriving from list or dict, a narrowed variable, an item, a container another holds too: coerce's error, as before)
    u = " | ".join([s for s in scalars if s == it or s == vt])
    ann = f"list[{u}]" if is_list(container) else f"dict[{typestr(targs(container)[0])}, {u}]"
    self.err(f"expected {typestr(it)}, got {typestr(vt)}: '{label}' holds {typestr(it)} {'items' if is_list(container) else 'values'}; annotate {'it' if at == label else 'the field'} with their union ({at}: {ann} = ...)")
    return False

def items_join_wanted(self, target: Node, container: str, vt: str) -> bool:
    # a store of a value of type vt into container, a list (an item) or a dict (a value) that a
    # variable target holds as its own (own_binding), where the items and vt together are ints
    # and floats, and the store fails: unless this is the last pass, the next pass types the
    # variable's bindings with their union, as if annotated so (items_join), in the function's
    # attempt, which any error declines, and the store is dropped (as coerce's join_hint drops
    # one). Not where the function annotates the variable, or returns or yields what reads it,
    # nor where a module opts in to promoting ints, which a list of ints holds whole and the
    # union would hold in 64 bits (docs/python-int.md)
    it = elem(container) if is_list(container) else targs(container)[1] if is_dict(container) else ""
    ms = (umembers(it) if is_union(it) else [it]) + (umembers(vt) if is_union(vt) else [vt])
    if it == vt or len([m for m in ms if m != "int" and m != "float"]) > 0 or "int" not in ms or "float" not in ms:
        return False
    if self.widens(vt, it) or self.converts(vt, it) or self.boxes(vt, it):
        return False  # (a store that may succeed)
    if target.kind != "name" or target.s in self.curfn.params or self.joinkind != "" or self.drying > 0 or self.curfn.ll in self.guessed or int_lists() or self.rtmode or self.last_pass():
        return False
    attempt = f"items-join:{self.fnkey(self.curfn)}"
    key = attempt + ":" + target.s
    if self.hint_has(key) or self.is_declined(attempt) or self.qtype(target.s) != container or not self.own_binding(target.s, True) or self.items_kept(target.s):
        return False
    u = self.union_type(["int", "float"])
    self.newhints[key] = self.ctype("list", [u]) if is_list(container) else self.ctype("dict", [targs(container)[0], u])
    self.newhints["items-join"] = "1"  # (that some binding has one: what items_join asks first)
    return True

def items_join_extend(self, target: Node, display: Node) -> bool:
    # xs += D or xs.extend(D), D a list display of int and float literals (number_kinds), of a
    # variable xs whose list's items are the other kind: items_join_wanted's join, which drops
    # the statement as it drops a store; False where nothing joins (the statement as before)
    if target.kind != "name" or display.kind != "list":
        return False
    kinds = number_kinds(display)
    t = self.qtype(target.s)
    if kinds == "-" or not is_list(t) or "?" in t:
        return False
    it = elem(t)
    vt = "float" if it == "int" and "float" in kinds else "int" if it == "float" and "int" in kinds else ""
    return vt != "" and items_join_wanted(self, target, t, vt)

def gen_items_kept(self, name: str) -> bool:
    # does the function or module code compiled here annotate variable name, or return or yield
    # a value that reads it (gives_back): what code outside the function would then take
    body = self.curfn.node.kids[2].kids if self.curfn.node.kind == "def" else self.curfn.node.kids
    if ann_target(body, name):
        return True
    for st in body:
        if gives_back(st, name):
            return True
    return False

def gen_items_join(self, n: Node) -> str:
    # the container type, list[int | float] or dict[K, int | float], that an earlier pass found
    # assignment n's variable takes ints and floats in (items_remedy), for n's new container, as
    # if annotated so; else "". The function's attempt it begins (one for all such variables of
    # the function) lasts to the function's end (gen_function restores xtry): any error there
    # declines it, and the next pass reports the store as before. Where a join of rows of numbers
    # began one already (expressions.py's number_rows_attempt), this join is made in it
    t0 = n.kids[0]
    if len(n.kids) != 2 or t0.kind != "name" or not fresh_container(n.kids[1]) or self.curfn is None or not self.hint_has("items-join"):
        return ""
    attempt = f"items-join:{self.fnkey(self.curfn)}"
    if not join_attempt(self.xtry) or not self.hint_has(attempt + ":" + t0.s) or self.is_declined(attempt):
        return ""
    if self.xtry == "":
        self.xtry = attempt
    return self.hint(attempt + ":" + t0.s)


def join_attempt(xtry: str) -> bool:
    # may a join of ints and floats begin its attempt where attempt xtry is the one under way:
    # none, or one of those joins' own (items_join, number_rows_attempt), which the two share so
    # that one never declines the other; not another kind, whose error must decline it alone
    return xtry == "" or xtry.startswith("items-join:") or xtry.startswith("number-rows:")

def gen_own_binding(self, name: str, extend: bool = False) -> bool:
    # does variable name, a local of the function compiled here or a global that module code
    # reads, hold a container of its own (own_container, which extend passes on): what
    # items_remedy's annotation types
    if name in self.ltype and self.curfn.node.kind == "def":
        return own_container(self.curfn.node.kids[2].kids, name, extend)
    if name not in self.ltype and self.curfn.name == "<module>" and self.curfn.node.kind == "block":
        return own_container(self.curfn.node.kids, name, extend)
    return False  # (a global that a function reads: its bindings are elsewhere)

def gen_own_field_stores(self, field: str) -> bool:
    # does every module of the program but lib's own store only new containers to an attribute
    # named field, and give none away (own_field): what items_remedy's annotation of the field types
    lib = self.libdir + "/"
    lib = lib[2:] if lib.startswith("./") else lib
    for m in self.inits:
        if (self.libdir == "" or not self.mfile.get(m, "").startswith(lib)) and not own_field(self.inits[m].node, field):
            return False
    return True

def gen_typed_now(self, e: Node, own: str = "") -> bool:
    # can e be compiled here: every variable it reads has its type already (but own, the
    # variables of the comprehensions around e, space-separated)
    if e.kind == "name":
        if e.s in self.funcs or e.s in self.classes or e.s in self.aliases or e.s in own.split():
            return True
        t = self.rtype(e.s)
        if t != "":
            return "?" not in t and t != NONEVAR
        return not (e.s in self.assigned or e.s in self.mvars or e.s in self.nonevars)
    if e.kind == "listcomp":
        # [x for t in it if c]: x and c read the variables in t too, which the items of it type
        names: list[str] = []
        comp_names(e, names)
        inner = own + " " + " ".join(names)
        for i in range(len(e.kids)):
            if i != 1 and not self.typed_now(e.kids[i], own if i == 2 else inner):
                return False
        return True
    if e.kind == "lambda" or (e.kind in UNSUPPORTED and not (e.kind == "complex" and COMPLEXC in self.classes)):
        return False
    for k in e.kids:  # (x := v as v: typing it assigns nothing, see walrus)
        if not self.typed_now(k, own):
            return False
    return True

def gen_dry(self, e: Node, want: str = "") -> str:
    # the type of e (where want is expected), compiled into blocks that are dropped (an error
    # after it is still the read's)
    blk = self.blk
    blocks = self.fn.blocks
    loops = self.fn.loops
    cur = self.cur
    term = self.term
    line = self.line
    first = self.n  # (a label that the run makes has a number past it)
    self.blk = Blk("")
    self.fn.blocks = []
    self.fn.loops = []
    self.drying += 1
    # (what its code does to attributes has not happened, and the values it reads are dropped
    # with its blocks: the facts of narrowed attribute paths, unions.py)
    pcall = self.pcall
    pmark = self.path_mark()
    preads = len(self.preadn)
    self.pdry += 1
    self.psess.append(self.pdry)
    # (nor have its yields and calls made a closure's tests stale: cell_void)
    cells: dict[str, str] = {}
    for nm in self.narrowed:
        if nm in self.fn.build.cellyield or nm in self.fn.build.cellcall:
            cells[nm] = self.narrowed[nm]
    stale = [nm for nm in cells if STALE + nm in self.narrowed]
    t = self.expr(e, want).t
    for nm in cells:
        if nm not in self.narrowed:
            self.narrowed = dict(self.narrowed)
            self.narrowed[nm] = cells[nm]
            if nm not in stale:
                self.narrowed.pop(STALE + nm, "")
    self.psess.pop()
    self.path_undo(pmark, [], [])
    self.pcall = pcall
    while len(self.preadn) > preads:
        self.preadn.pop()
        self.preadv.pop()
        self.preads.pop()
        self.preadb.pop()
    self.drying -= 1
    self.blk = blk
    self.fn.blocks = blocks
    self.fn.loops = loops
    self.cur = cur
    self.term = term
    self.line = line
    # A check that the run built in a try region of its own (a loop that owns its generator has
    # one) keys its raise block by that region's landing block (guard), which went with the run's
    # blocks. Placed at the function's end, the raise block would raise to a block that is not
    # there, which eh_ir cannot lower in a program with a try statement. It goes too: no later
    # check has its key, as no later label has the landing block's number
    for key in [k for k in self.fn.coldh if label_number(self.fn.coldh[k]) > first]:
        del self.fn.cold[key]
        del self.fn.coldh[key]
    return t

def gen_fill(self, n: Node, m: str, args: list[Node], want: str = "") -> Val:
    # name.append(v), insert(i, v) or extend(xs) on a list, and name.setdefault(k, v) or
    # name.get(k, default) on a dict (where want, the type expected of the call, types an
    # empty default), whose variable has no type yet: the items decide it
    name = n.s
    self.allowq = True
    o = self.read(n)
    self.allowq = False
    for a in args:
        if a.kind == "kw" and m != "update":  # (which takes keywords: below, d's type is asked for)
            self.err(f"keyword arguments to {'list' if is_list(o.t) else 'dict'}.{m}() are not supported; pass them by position")
    if is_list(o.t) and (m == "append" or m == "extend" or m == "insert") and len(args) == (2 if m == "insert" else 1):
        if empty_display(args[-1]):
            self.no_type(name)  # (xs.append([]) shows nothing of what xs holds)
        # (an object as insert's index stays an error here: CPython asks it for __index__()
        # once the value is evaluated too, which is evaluated below)
        i = self.ival(args[0], "", False) if m == "insert" else Val("0", "int")
        if m == "extend" and self.is_mapcall(args[0]):
            args = [self.mapgen(args[0])]
        if m == "extend" and args[0].kind == "listcomp" and args[0].s == "gen":
            # (item by item, as bmethod's)
            if NONE_ITEM in o.t:
                self.err(f"cannot infer the type of '{short(name)}', a list of None so far, from the items of a generator: annotate it ({short(name)}: list[T | None] = ...)")
            self.refine(name, self.listcomp(args[0], "", "", o.v).t)
            return Val("null", "None")
        v = self.consume(args[-1], "") if m == "extend" else self.expr(args[-1], "")
        if m == "extend" and is_gen(v.t) and NONE_ITEM not in o.t:
            # (a generator's items as it yields them, as a generator expression's above: #1841; into
            # a list of None so far, a list of its items first, below, whose type none_extend widens)
            it = mk("name", "__item", self.line, [])
            self.refine(name, self.listcomp(mk("listcomp", "gen", self.line, [it, made_var("__item", self.line), self.owned_node(v)]), "", "", o.v).t)
            return Val("null", "None")
        if m == "extend" and is_gen(v.t) and self.obj_into(v, o, "list", name):
            return Val("null", "None")  # (into a list of None so far: its items as it yields them, obj_into)
        if m == "extend":
            obj = v.t in self.classes  # (an object's items as it gives them where it can: obj_into)
            v = self.as_list(v, "extend", o if obj else None, "list", name)
            if obj and v.t == "None":
                return v
        if m == "extend" and not is_list(v.t):
            self.err(f"cannot extend a list with {v.t}")
        nones = NONE_ITEM in o.t
        self.refine(name, v.t if m == "extend" else self.ctype("list", [v.t], not nones))
        if nones and m == "extend":
            self.none_extend(name)
        if nones and m != "extend":
            v = self.coerce(v, elem(self.qtype(name)))  # (into a list of None: T | None)
        elif m != "extend" and self.qtype(name) == "list[dyn]":
            v = self.coerce(v, "dyn")  # (an Any container's box, which a list of them holds: ctype)
        if m != "extend":
            v = self.list_hold(v, v.t)  # (a tuple of ints: held, bigints.py)
        if m == "append":
            self.list_store(Val(o.v, self.qtype(name)), v, "append")
        elif m == "insert":
            self.list_store(Val(o.v, self.qtype(name)), v, "insert", i.v)
        else:
            self.rt("pys_list_extend", "void", [f"ptr {o.v}", f"ptr {v.v}"])
        return Val("null", "None")
    if is_set(o.t) and m == "add" and len(args) == 1 and args[0].kind != "kw":
        if self.empty_of(args[0]) != "":
            self.no_type(name)  # (s.add(()) is an error where it is compiled; this one shows nothing)
        v = self.expr(args[0], "")
        self.refine(name, self.ctype("set", [v.t]))
        t = self.qtype(name)
        self.set_store(o.v, self.set_coerce(v, selem(t)), selem(t))
        return Val("null", "None")
    if is_set(o.t) and m == "update" and len(args) == 1 and args[0].kind == "listcomp" and args[0].s == "gen":
        # (item by item, as smethod's)
        self.refine(name, self.listcomp(args[0], "", "", o.v, None, "set").t)
        return Val("null", "None")
    if is_set(o.t) and m == "update" and len(args) == 1 and args[0].kind != "kw":
        if none_display(args[0]) == "list":
            v = self.siter(args[0], "", "set.update()")
        else:
            v = self.consume(args[0], "")
            if is_gen(v.t):
                # (a generator's items as it yields them, as a generator expression's above: #1841)
                it = mk("name", "__item", self.line, [])
                self.refine(name, self.listcomp(mk("listcomp", "gen", self.line, [it, made_var("__item", self.line), self.owned_node(v)]), "", "", o.v, None, "set").t)
                return Val("null", "None")
            if unopt(v.t) in self.classes and unopt(v.t) not in self.nts:
                # (an object's items as it gives them where it can: obj_into)
                v = self.as_list(self.unwrap(v, "TypeError: 'NoneType' object is not iterable"), "set", o, "set", name)
                if v.t == "None":
                    return v
            v = self.sitems(v, "", "set.update()", "")
        self.refine(name, self.ctype("set", [self.iter_elem(v.t)]))
        self.supdate(o.v, v, selem(self.qtype(name)))
        return Val("null", "None")
    if is_set(o.t) and m == "update" and len(args) > 1 and args[0].kind != "kw":
        # s.update(xs, ys, ...): the first one's elements decide the type, then smethod runs it
        # for a set of that type (each argument evaluated before any is added, as CPython does:
        # the first one's value is taken now, and its items at its turn)
        a = self.mapgen(args[0]) if self.is_mapcall(args[0]) else args[0]
        if (a.kind != "listcomp" or a.s != "gen") and not self.iterator_call(a):
            a = self.vnode(self.consume(a, ""))
        item = made_var("__item", a.line)
        g = a if a.kind == "listcomp" else mk("listcomp", "gen", a.line, [item, item, a])
        et = elem(self.dry(mk("listcomp", "", a.line, g.kids)))  # (the type of a list of its items)
        et = self.none_items(et) if is_tuple(et) else et
        if self.elem_problem(et) != "":
            self.err(self.elem_problem(et))
        self.refine(name, self.ctype("set", [et]))
        return self.smethod(Val(o.v, self.qtype(name)), m, [a] + args[1:])
    if is_dict(o.t) and (m == "setdefault" or m == "get") and len(args) == 2:
        if self.empty_of(args[1]) != "" and (want == "" or "?" in want):
            self.no_type(name)
        k = self.expr(args[0], "")
        v = self.expr(args[1], want if "?" not in want else "")
        self.refine(name, self.ctype("dict", [k.t, v.t], NONE_ITEM not in o.t))
        if NONE_ITEM in o.t:
            v = self.coerce(v, targs(self.qtype(name))[1])  # (into a dict of None values: T | None)
        elif self.qtype(name) == "dict[dyn,dyn]":
            k = self.store_key(k, "dyn")  # (a dict of Any containers holds boxes, keys too: ctype)
            v = self.coerce(v, "dyn")
        elif self.dict_int(self.qtype(name)) and not is_opt(k.t) and (v.t == "int" or v.t == BIG):
            # (whose values may be past 64 bits, as a later run of this call may find, and so may
            # its key: bigints.py)
            d = Val(o.v, self.qtype(name))
            return self.big_dict_call(d, m, k, "" if k.t == BIG else self.to_slot(k), self.to_big(v), True, self.key_fx(targs(d.t)[0]))
        if k.t == BIG and self.dict_bigkey(self.qtype(name)):
            fn = "pys_dict_bkey_setdefault" if m == "setdefault" else "pys_dict_bkey_get"  # (a key past 64 bits: bigints.py)
            return self.from_slot(self.rt(fn, "i64", [f"ptr {o.v}"] + self.dict_key_args(k, "") + ["i64 " + self.to_slot(v)], self.key_fx("int")), v.t)
        return self.from_slot(self.rt(f"pys_dict_{m}", "i64", [f"ptr {o.v}", "i64 " + self.to_slot(k), "i64 " + self.to_slot(v)], self.key_fx(targs(self.qtype(name))[0])), v.t)
    # any other method: the type a later use shows (or an error), then the method as usual
    return self.method(self.load_name(name), m, args)

def gen_default_want(self, r: Node, m: str, args: list[Node], vt: str) -> str:
    # d.setdefault(k, []).append(v) (or insert), or d.setdefault(k, {})[k2] = v (m "[]", args
    # [k2], vt the type of v), where d has no type yet: the type of the value, which then
    # types the empty default (see fill); else ""
    if r.kind != "call" or len(r.kids) != 3 or r.kids[0].kind != "attr" or r.kids[0].s != "setdefault" or r.kids[0].kids[0].kind != "name":
        return ""
    d = r.kids[2]
    if "?" not in self.rtype(r.kids[0].kids[0].s) or self.empty_of(d) == "":
        return ""
    if self.empty_of(d) == "set":
        return self.ctype("set", [self.dry(args[0])]) if m == "add" and len(args) == 1 and args[0].kind != "kw" else ""
    if m == "[]" and d.kind == "dict":
        return self.ctype("dict", [self.dry(args[0]), vt])
    if d.kind == "list" and ((m == "append" and len(args) == 1) or (m == "insert" and len(args) == 2)) and args[-1].kind != "kw":
        return self.ctype("list", [self.dry(args[-1])])
    return ""

def gen_new_global(self, name: str, t: str) -> None:
    if self.xtry.startswith("narrow:") and self.holds_union(t, []):
        # (a union isinstance(x, (A, B)) narrowed x to would type a global that a function's
        # store creates (global items; items = x) for code outside the attempt: declined, as
        # none_global_resolve declines one that only None was given so far)
        self.err(f"'{short(name)}' would take a union that a narrowing made")
    if self.hint_has("global:" + name):
        t = self.hint("global:" + name)  # (a join's type: as if annotated, see join_hint)
    elif t == NONEVAR:
        t = self.hint("none-global:" + name, t)
    self.refine_global(name, t)  # (logged: compiling a function again takes it back, tried_back)
    self.global_var(f"@g.{name}", t)
    if name in self.gflag:
        self.global_var(f"@g.{name}.def", "bool")
    if numeric_identity(t) and self.global_identity(name):
        # (the box of its binding as an Any value, as a local's: alloca; a root, as a dyn global is.
        # Every module's in a program that uses dynamic Any: fn_identity)
        self.gidbox[name] = f"@g.{name}.box"
        self.global_var(self.gidbox[name], "dyn")

def gen_declare(self, name: str, t: str) -> None:
    if self.is_global(name):
        if name not in self.gtypes:
            if t == NONEVAR:
                t = self.hint("none-global:" + name, t)
            self.new_global(name, t)
        old = self.gtypes[name]
    elif name in self.ltype:
        old = self.ltype[name]
    else:
        self.alloca(t, name)
        old = t
    if old != t and self.hint("global:" + name, "") != old:
        self.err(f"'{name}' was declared as {old}, not {t}")

def gen_store_name(self, name: str, v: Val, retype: bool = False) -> None:
    if v.t == NONEVAR:
        # A provisional read is null-only on this pass. Its local/global pending entry
        # forces replay if it later widens; a source that stays unresolved stores only
        # None. A restarted copy can therefore consume its own inferred payload hint.
        v = Val("null", "None")
    if name in self.curfn.sentinels and not self.is_global(name) and not holds_no_object(v.t) and not (v.t == "dyn" and self.ltype.get(name, "") == "dyn"):
        # (p is S of sentinel parameter p is decided by p's type, the sentinel's where the call
        # left p out, see static: another object() that p held would be taken for S. A dynamic p
        # is tested at run time)
        self.err(f"assigning sentinel parameter '{name}' a value that may be an object() is not supported: its tests 'is {short(self.curfn.sentinels[name])}' are decided by its type")
    if name in self.noneglobals and name not in self.ltype:
        if v.t != "None":
            self.err(f"'{name}' is None in its module's code: giving it a {v.t} elsewhere (a function or another module) is not supported")
        return
    if self.is_global(name):
        if name in self.constflags and v.v != self.constflags[name].lower():
            # (through the module, m.TYPE_CHECKING = x, also after its own import of itself:
            # false_flag() and Loader.platform_flags() leave no other store)
            lit = self.constflags[name]
            self.err(f"assigning '{owner(name)}.{short(name)}' anything but the literal {lit} is not supported: its module assigns it {lit} once, so its tests of it are decided at compile time")
        if name not in self.gtypes:
            t0 = self.none_type(name) if v.t == "None" and self.modlevel else ""
            if v.t == "None" and t0 == "" and self.dyn_global_ahead(name, "None"):
                t0 = "dyn"  # (module code assigns it an Any value later: dynamic.py)
            if v.t == "None" and t0 == "":
                # None so far (module code's other values for it are typed here, as far as they
                # can be): the first value of another type the program gives it gives it its
                # type, T | None, as for a local (see none_global)
                t0 = NONEVAR
            if v.t == "":
                self.err(f"cannot infer the type of '{name}'; add a type annotation")
            t0 = t0 if t0 != "" else v.t
            if t0 != "dyn" and self.dyn_global_ahead(name, t0):
                t0 = "dyn"  # (module code assigns it an Any value later: dynamic.py)
            self.declare(name, t0)
        t = self.gtypes[name]
        if t == NONEVAR and v.t != "None" and v.t != NONEVAR:
            t = self.none_global_store(name, v)
        if NONE_ITEM in t and same_kind(t, v.t) and "?" not in v.t:
            self.err(f"cannot infer the type of '{short(name)}' from a {tname(t)} of None and a {typestr(v.t)}; annotate it ({short(name)}: {'list[T | None]' if is_list(t) else 'dict[K, V | None]'} = ...)")
        if "?" in t and same_kind(t, v.t) and "?" not in v.t:
            self.refine(name, v.t)
            t = v.t
        was = self.join_at("global", name, t)  # (a value it does not take may widen it: join_hint)
        cv = self.coerce(v, t, self.assigned_to(v, t, name))
        self.join_at(was[0], was[1], was[2])
        self.mem_store(Val(f"@g.{name}", "&" + t), cv)
        if name in self.gflag:
            self.mem_store(Val(f"@g.{name}.def", "&bool"), Val("true", "bool"))
        if name in self.gidbox and numeric_identity(t):
            self.dyn_id_store(self.gidbox[name], v, t)  # (the object it now holds: dyn_box)
    else:
        if name in self.compshare and name in self.compvars and not self.widens(v.t, self.compshare[name]) and not (v.t in ["int", BIG] and self.compshare[name] in ["int", BIG]):
            # (a comprehension's for clause that binds it into an earlier clause's variable, which
            # keeps its type: see the statement "compfor")
            self.err(f"comprehension variable '{name}' is {typestr(self.compshare[name])} in an earlier for clause and {typestr(v.t)} in a later one, and a clause between them can read either (not supported)")
        if name in self.nonevars and name not in self.ltype and name not in self.compvars:
            # a parameter whose argument is None: assigning None keeps it so; any other value
            # gives it that type from here on, which only code outside branches and loops can do
            if v.t == "None":
                return
            if self.branch > 0:
                self.err(f"'{name}' is None here, and giving it a {v.t if '?' not in v.t else v.t[: v.t.find('[')]} inside an if branch or a loop is not supported")
            self.nonevars[name] = self.line
        if retype and name in self.ltype and name not in self.nonevars and self.local_hint(name) == "":
            old = self.ltype[name]
            # A None/empty binding still needs the existing inference machinery.
            # Compatible stores retain their slot, including optional boxing and
            # class upcasts. Only a concrete incompatible type starts a new one.
            if old != NONEVAR and "?" not in old and v.t != "" and v.t != "None" and "?" not in v.t and not self.widens(v.t, old) and not self.converts(v.t, old):
                ended = self.lreg[name]
                self.alloca(v.t, name)
                if self.lreg[name] != ended:
                    self.fn.retired[self.lreg[name]] = ended  # (its binding ends at this store: keep_bindings)
                if name in self.narrowed:
                    del self.narrowed[name]
                self.lkk.pop(name, "")
        if name not in self.ltype and self.dyn_widened(name):
            self.alloca("dyn", name)  # (one that an Any value is assigned later: dyn_widen)
        elif name not in self.ltype and self.local_hint(name) != "":
            self.alloca(self.local_hint(name), name)  # (a join's type: as if annotated, see join_hint)
        elif name not in self.ltype and v.t == "None":
            # first None: T | None, typed by the first store of another value, or by a read
            # that needs the type before it (see none_read)
            self.alloca(self.hint(f"none:{self.fnkey(self.curfn)}|{name}", NONEVAR), name)
        elif name not in self.ltype:
            self.alloca(v.t, name)
        t = self.ltype[name]
        if t == NONEVAR and v.t != "None":
            if v.t == "dyn":
                self.dyn_none_first(name)  # (the None it holds is a null pointer: dynamic.py)
            if self.optional(v.t) == "":
                self.err(f"'{name}' is assigned None and {typestr(v.t)}, and None/Optional is only supported for {OPTTYPES}")
            t = self.optional(v.t)
            self.none_resolve(name, t)
        if NONE_ITEM in t and same_kind(t, v.t) and "?" not in v.t:
            self.err(f"cannot infer the type of '{short(name)}' from a {tname(t)} of None and a {typestr(v.t)}; annotate it ({short(name)}: {'list[T | None]' if is_list(t) else 'dict[K, V | None]'} = ...)")
        if "?" in t and same_kind(t, v.t) and "?" not in v.t:
            self.refine(name, v.t)
            t = v.t
        if v.t == "dyn" and t != "dyn":
            self.dyn_widen(name, t)  # (an Any value: the next compilation makes the variable dynamic)
        was = self.join_at("local", name, t)  # (a value it does not take may widen it: join_hint)
        cv = self.coerce(v, t, self.assigned_to(v, t, name))
        self.join_at(was[0], was[1], was[2])
        self.mem_store(Val(self.lreg[name], "&" + t), cv)
        if name in self.lflag and name not in self.compvars:
            self.mem_store(Val(self.lflag[name], "&bool"), Val("true", "bool"))
        if name in self.owned:
            self.mem_store(Val(self.owned[name], "&int"), Val("0", "int"))  # (a value others may hold: str_append)
        if name in self.idbox and numeric_identity(t):
            self.dyn_id_store(self.idbox[name], v, t)  # (the object it now holds: dyn_box)
        if name in self.fn.build.lazyrev:
            rev = Val(self.fn.build.lazyrev[name], "&int")  # (no longer a field's object: lazy_on)
            self.mem_store(rev, Val(self.scalar("add", [self.mem_load(rev), Val("1", "int")]), "int"))
        # (a local a closure assigns (nonlocal) keeps its declared type: a call may run the
        # closure, as narrowable says)
        u = unopt(t)
        held = "" if name in self.nlw and (is_opt(t) or is_union(u) or (u in self.classes and self.classes[u].tag > 0)) else self.holds(t, v.t)
        if held == "":
            self.narrowed.pop(name, "")
        else:
            self.narrowed[name] = held  # (it holds a value, of type held)
        if name not in self.nlw and name not in self.compvars and t in self.classes and v.t in self.classes and v.t != t and self.derives(v.t, t) and not self.is_iface(t) and not self.is_iface(v.t):
            self.narrowed[HELD + name] = v.t  # (see held_class)
        else:
            self.narrowed.pop(HELD + name, "")

def gen_assigned_to(self, v: Val, t: str, name: str) -> str:
    # what names value v assigned to variable name of type t, for coerce's error
    return f"the value assigned to '{short(name)}' ({typestr(t)})" if is_opt(v.t) else ""

def gen_target_type(self, n: Node, base: bool = False) -> str:
    # expected type of an assignment target (types empty [] / {} literals): a name, or a
    # chain of attributes and subscripts on one (g.groups["a"], d["x"]["y"]), whose base
    # name is only read, so in a function it can be a module-level variable
    if n.kind == "name":
        if base and n.s in self.narrowed and self.narrowable(n.s):
            return self.narrowed[n.s] if self.narrowed[n.s] != "dyn[int]" and self.narrowed[n.s] != "dyn[tested]" else "dyn"
        if base and n.s not in self.ltype and (n.s not in self.assigned or n.s in self.gdecl):
            return self.gtypes.get(n.s, "")
        if n.s not in self.ltype and n.s not in self.gtypes:
            # (a join's type of a variable not yet bound, as an annotation: see join_hint)
            return self.hint("global:" + n.s) if self.is_global(n.s) else self.local_hint(n.s)
        return self.ltype.get(n.s, self.gtypes.get(n.s, "") if self.is_global(n.s) else "")
    if n.kind == "slice":
        t = unopt(self.target_type(n.kids[0], True))
        if self.bdecays(t, BSTORE) and "?" not in self.bbase(t):
            t = self.bbase(t)  # (builtin_bases.py)
        return t if is_list(t) or t == "dyn" else ""
    if n.kind == "attr" or n.kind == "index":
        t = self.target_type(n.kids[0], True)
        if n.kind == "attr" and n.kids[0].kind == "name" and n.kids[0].s in self.classes and n.kids[0].s not in self.ltype:
            ci = self.classes[n.kids[0].s]
            if n.s in ci.ftypes and self.hint_has("container-items:" + self.field_key(ci, n.s)):
                return ci.ftypes[n.s]  # (a fresh RHS of a marked class-variable store)
        if n.kind == "attr" and t == "" and any(storage_key.startswith("container-items:field:") and storage_key.endswith("." + n.s) for storage_key in self.hint_scan("container-items:field:")):
            # A call receiver is evaluated after the RHS at runtime. Its static
            # field layout can still type a fresh RHS without executing that call.
            actual = unopt(self.dry(n.kids[0]))
            if actual in self.classes and n.s in self.classes[actual].ftypes and self.hint_has("container-items:" + self.field_key(self.classes[actual], n.s)):
                return self.classes[actual].ftypes[n.s]
        if n.kind == "index" and self.bdecays(t, BSTORE) and "?" not in self.bbase(t):
            t = self.bbase(t)  # (an item of the builtin container its class derives from: builtin_bases.py)
        if t == "dyn":
            return "dyn"  # (an Any value's item or attribute: a display stored there holds Any values, cont[k] = {})
        if n.kind == "attr" and self.is_prop(t, n.s):
            ms = self.classes[t].methods
            s = n.s + ".setter"
            return ms[s].ptypes[1] if s in ms and len(ms[s].ptypes) > 1 else ""  # (its setter's value)
        if n.kind == "attr" and t in self.classes:
            return self.classes[t].ftypes.get(n.s, "")
        if n.kind == "index" and is_list(t):
            return elem(t)
        if n.kind == "index" and is_dict(t):
            return targs(t)[1]
        if n.kind == "index" and self.value_union(self.rec_type(t)):
            # (a closed union's list or dict member takes the store, ustore: a display stored
            # there is made of its items' type, doc["rows"][0]["tags"] = [])
            items = self.usub_items(unopt(self.rec_type(t)))
            joined = self.union_type(items) if len(items) > 0 else "!"
            return "" if joined.startswith("!") else joined
        if n.kind == "index" and t in self.classes and "__setitem__" in self.classes[t].methods and len(self.classes[t].methods["__setitem__"].ptypes) > 2:
            return self.classes[t].methods["__setitem__"].ptypes[2]
        if base and n.kind == "index" and is_tuple(t) and self.dyn_policy(n.line):
            # (a tuple's Any item, at a constant index as the tuple's subscript takes one, -1 and
            # True too: pair[1][k] = {}, pair[-1][k] = {})
            k = n.kids[1]
            neg = k.kind == "unary" and k.s == "-" and k.kids[0].kind == "int"
            d = k.kids[0].s if neg else k.s if k.kind == "int" else "1" if k.kind == "True" else "0" if k.kind == "False" else ""
            if not d.isdigit() or len(d) > 3:
                return ""
            ts = targs(t)
            j = -int(d) if neg else int(d)
            if j < 0:
                j += len(ts)
            return "dyn" if 0 <= j < len(ts) and ts[j] == "dyn" else ""
    if base and n.kind == "call" and self.dyn_policy(n.line):
        # (a call's Any value, in a module that compiles Any so: f()[k] = {}, o.f().x = []. CPython
        # calls it after it evaluates the value stored, so nothing is compiled ahead: a call is
        # Any where its function, not a local of that name, is declared to return Any, or where
        # it calls through an Any value)
        c = n.kids[0]
        if c.kind == "name" and c.s in self.funcs and c.s not in self.ltype and c.s not in self.assigned:
            f = self.funcs[c.s]
            return "dyn" if not f.generic and f.ret == "dyn" else ""
        if c.kind != "attr":
            return "dyn" if self.target_type(c, True) == "dyn" else ""
        t = self.target_type(c.kids[0], True)
        if t in self.classes and c.s in self.classes[t].methods:
            m = self.classes[t].methods[c.s]
            return "dyn" if not m.generic and not m.prop and m.ret == "dyn" else ""
        return "dyn" if t == "dyn" else ""
    if base and n.kind == "ifexp" and self.dyn_policy(n.line):
        return "dyn" if self.target_type(n.kids[1], True) == "dyn" and self.target_type(n.kids[2], True) == "dyn" else ""  # (Any either way)
    return ""

def gen_ustore(self, o: Val, t: Node, v: Val) -> None:
    # o[k] = v for a closed union o of builtin values (expressions.py's usubscript reads one): k
    # is evaluated once, then the list or dict that the box's tag names takes the store as a
    # value of its own type does, v coerced to its items' type. A member that takes no item
    # assignment, or no index of k's type, raises CPython's TypeError. A dict whose keys are of
    # another type than k raises TypeError too, where CPython adds the key
    # (tests/deviations/union_store_key.py): the dict's layout holds keys of one type.
    u = unopt(o.t)
    index = self.expr(t.kids[1], "")
    kt = index.t
    if kt not in ["int", "bool", "str", BIG]:
        self.err(f"assigning an item of a closed union value ({typestr(o.t)}) at {typestr(kt)} is not supported: narrow the value with isinstance() first, or index it with an int or a str")
    o = self.unone(o, "'NoneType' object does not support item assignment")
    end = self.label()
    tag = self.mload('int', o.v)
    members = umembers(u)
    for i in range(len(members)):
        m = members[i]
        nxt = self.label() if i + 1 < len(members) else ""
        if nxt != "":
            arm = self.label()
            self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(self.utag(m)), "int")).v, arm, nxt)
            self.place(arm)
        if not (is_list(m) or is_dict(m)):
            self.raise_("TypeError", self.sconst(f"'{tname(m)}' object does not support item assignment"))
        elif is_list(m) and kt == "str":
            self.raise_("TypeError", self.sconst("list indices must be integers or slices, not str"))
        elif is_dict(m) and (targs(m)[0] == "str") != (kt == "str"):
            self.raise_("TypeError", self.sconst(f"expected a {typestr(targs(m)[0])} key, got {tname(kt)}"))
        else:
            item = self.uget(Val(o.v, u), m)
            # (a list's index as an int: a bool's, or a promoting int's, bigints.py)
            at = self.as_int(index) if kt == "bool" or (kt == BIG and not is_dict(m)) else index
            self.assign(mk("index", "", t.line, [self.vnode(item), self.vnode(at)]), v)
            self.br(end)
        if nxt != "":
            self.place(nxt)
    self.place(end)

def plain_value_dict(self, o: Node, t: str) -> bool:
    # whether o, the object of an index store o[k] = v of a v of type t, is statically a dict whose
    # values are of t (probe_type): such a dict stores v's number without its object, so the store
    # itself needs no box of it (gen_assign), unlike a list's identity companion or a dict of Any values
    d = unopt(self.probe_type(o))
    return is_dict(d) and targs(d)[1] == t


def gen_assign(self, t: Node, v: Val, more: bool = False) -> None:
    # more: a later target of the same statement takes v too (d[k] = x = v)
    k = t.kind
    if k in ["name", "attr"] and inferred_container_assignment(self, t, self.joinsrc, self.target_type(t), v.t):
        return
    if k == "tuple" or k == "list":
        v = bborrow(self, v, BITER)
    if (k == "tuple" or k == "list") and self.bdecays(v.t, BITER):
        v = self.bview(v)  # (a, b = o: the items of the builtin container its class derives from, builtin_bases.py)
    if k == "index" and t.kids[0].kind == "attr" and t.kids[1].kind != "slice" and self.dotted(t.kids[0]) == "os.environ":
        # os.environ[name] = value: the process's environment, as os.environ.__setitem__() sets it
        name = self.coerce(self.expr(t.kids[1], "str"), "str", "the name in os.environ[...]")
        self.rt("pys_environ_set", "void", [f"ptr {name.v}", f"ptr {self.coerce(v, 'str', 'the value of os.environ[...]').v}"])
        return
    if k == "index" and self.list_id_kind(self.ctype("list", [v.t])) != 0 and v.idslot != "" and (more or not plain_value_dict(self, t.kids[0], v.t)):
        # The target and index can run callbacks after the RHS was read. A dict of numbers keeps no
        # object, but a later target must still get the object read before they ran.
        v.idfrom = self.dyn_id_box(v).v
    if k == "badattr":
        self.err(t.s)
    if k in UNSUPPORTED:
        self.err(UNSUPPORTED[k])
    if k == "cmpmissing":
        # A fixed-slot comparison operand cannot acquire this field. The RHS
        # has already run; evaluate the target and raise at the actual store.
        o = self.expr(t.kids[0], "")
        if not self.frozen_store(o, t.kids[1].s):
            self.raise_("AttributeError", self.sconst(f"'{own_name(o.t)}' object has no attribute '{t.kids[1].s}'"))
        return
    if starred_target(t):
        self.star_assign(t, v)
    elif k == "name":
        self.store_name(t.s, v)
    elif k == "attr" and self.dotted(t) != "":
        self.err(f"assigning to {self.dotted(t)} is not supported; change its value in place")
    elif k == "attr" and t.s == "__module__" and t.kids[0].kind == "name" and t.kids[0].s in self.xmods and t.kids[0].s not in self.ltype:
        self.exc_set_module(t.kids[0], v)
    elif k == "attr" and t.kids[0].kind == "name" and t.kids[0].s in self.classes and t.kids[0].s not in self.ltype:
        ci = self.cvar(t.kids[0], t.s)
        if not inferred_container_assignment(self, t, self.joinsrc, ci.ftypes[t.s], v.t):
            self.class_store(ci, t.s, v)
    elif k == "attr":
        o = self.expr(t.kids[0], "")
        if self.reference_union(o.t) or (self.rolex != o.v and self.role_field(o.t, t.s)):
            end = self.label()
            narrow = dict(self.narrowed)
            for lf in self.refl_split(o, False, True):
                self.place(lf.label)
                self.narrowed = dict(narrow)
                if lf.c == "None":
                    self.raise_("AttributeError", self.sconst(f"'NoneType' object has no attribute '{t.s}' and no __dict__ for setting new attributes"))
                elif lf.c not in self.classes:
                    # (CPython's file objects take new attributes, which a native file cannot)
                    self.err(f"type {typestr(o.t)} has no attribute '{t.s}'")
                else:
                    actual = self.classes[lf.c].ftypes.get(t.s, "")
                    setter = t.s + ".setter"
                    if self.is_prop(lf.c, t.s) and setter in self.classes[lf.c].methods and len(self.classes[lf.c].methods[setter].ptypes) == 2:
                        actual = self.classes[lf.c].methods[setter].ptypes[1]
                    if actual == "" and t.s not in self.classes[lf.c].methods:
                        # CPython adds the attribute to an object with a __dict__, which a
                        # native layout cannot: rejected, as for one class (field). A frozen
                        # dataclass and a class with only __slots__ raise as CPython does
                        if not self.frozen_store(lf.v, t.s):
                            if not self.classes[lf.c].slotlimit:
                                self.err(f"type {typestr(o.t)} has no attribute '{t.s}'")
                            self.raise_("AttributeError", self.sconst(f"'{own_name(lf.c)}' object has no attribute '{t.s}' and no __dict__ for setting new attributes"))
                    elif self.curfn.cmprebind != "" and actual != v.t and ((is_list(actual) and is_list(v.t)) or (is_dict(actual) and is_dict(v.t)) or (is_set(actual) and is_set(v.t))):
                        # A runtime-selected typed boundary must not suppress
                        # a valid store through another member of this union.
                        if not self.frozen_store(lf.v, t.s):
                            self.raise_("TypeError", self.sconst(f"expected {typestr(actual)}, got {typestr(v.t)}"))
                    else:
                        self.rolex = lf.v.v if self.role_field(lf.c, t.s) else ""  # (exactly lf.c here)
                        try:
                            self.assign(mk("attr", t.s, t.line, [self.vnode(lf.v)]), v)
                        finally:
                            self.rolex = ""
                if not self.term:
                    self.br(end)
            self.narrowed = narrow
            self.place(end)
            return
        if o.t == "dyn":
            self.dyn_setattr(o, t.s, v)  # (a field of its box's class: dynamic.py)
            return
        if self.is_prop(o.t, t.s):
            self.prop_store(o, t.s, v)
            return
        if o.t in self.classes and inferred_container_assignment(self, mk("attr", t.s, t.line, [self.vnode(o)]), self.joinsrc, self.classes[o.t].ftypes.get(t.s, ""), v.t):
            return  # (a computed receiver or reflective store has its actual field type here)
        # The native same-class comparison helper may be compiled before its
        # Any adapter. Discover a wholly new field here from the actual RHS,
        # without changing any ordinary field or marking the body unsupported.
        if o.t in self.classes and self.drying == 0 and self.curfn.cls != "" and self.curfn.name in XCMP and self.dyn_policy(self.curfn.node.line):
            ci = self.classes[o.t]
            if t.s not in ci.ftypes and t.s not in ci.methods and not ci.slotlimit and o.t not in self.nts and "frozen" not in ci.dcopts and ci.exc == "":
                key = "cmpfield:" + comparison_storage_key(self, ci) + "." + t.s
                ty = v.t
                if not self.hint(key, "").startswith("!") and self.hint(key, "") != ty:
                    self.newhints[key] = ty
                    comparison_record_write(self, t.s, ty)
                    raise Rejoin()
        self.glue_field(o, t.s)
        self.deferred_field_store(o, t.s, v)
        self.none_field_store(o, t.s, v)
        if v.t == DYN and o.t in self.classes and t.s in self.classes[o.t].ftypes and self.classes[o.t].ftypes[t.s] != DYN and t.s in self.field_root(self.classes[o.t], t.s).fdeferred:
            # (a dynamic value for a field that an earlier store typed, which only a method of its
            # class makes dynamic from the start: dyn_fields; as before deferred fields, an error)
            self.err(f"cannot infer the type of field '{t.s}': a store typed it {typestr(self.classes[o.t].ftypes[t.s])}, and this one assigns it a dynamic value; annotate it (self.{t.s}: Any = ...)")
        p = self.field(o, t.s, True)
        self.frozen(o.t, t.s)
        if not self.frozen_store(o, t.s):
            self.setfield(o, p, t.s, v)
    elif k == "index" and t.kids[0].kind == "name" and "?" in self.rtype(t.kids[0].s):
        # d[k] = v or xs[i] = v on an empty dict or list without a type: k and v decide it
        self.allowq = True
        o = self.read(t.kids[0])
        self.allowq = False
        if is_dict(o.t):
            kval = self.expr(t.kids[1], "")
            self.refine(t.kids[0].s, self.ctype("dict", [kval.t, v.t], NONE_ITEM not in o.t))
            dt = self.qtype(t.kids[0].s)
            kv = targs(dt)
            # (k and v as the dict holds them, as d[k] = v stores them where d's type is known: a
            # promoting int key by its entry, a tuple of ints in the held layout, T | None into a
            # dict of None values, an Any container's boxes, keys too: key_coerce, list_hold)
            kc = self.key_coerce(kval, kv[0])
            self.dict_put(Val(o.v, dt), kc, self.key_slot(kc), self.list_hold(v, kv[1]), kv)
        else:
            ix = self.ival(t.kids[1], "", True, None, "", True)
            self.refine(t.kids[0].s, self.ctype("list", [v.t], NONE_ITEM not in o.t))
            if NONE_ITEM in o.t:
                v = self.coerce(v, elem(self.qtype(t.kids[0].s)))  # (into a list of None: T | None)
            elif self.qtype(t.kids[0].s) == "list[dyn]":
                v = self.coerce(v, "dyn")  # (an Any container's box, which a list of them holds: ctype)
            self.list_store(Val(o.v, self.qtype(t.kids[0].s)), self.list_hold(v, v.t), "set", ix.v)
    elif k == "index" and self.hole_field(t.kids[0]) != "":
        self.field_hole_store(t, v)  # (o.name[k] = v of a field that held an empty dict or None items so far)
    elif k == "index":
        o = self.expr(t.kids[0], self.default_want(t.kids[0], "[]", [t.kids[1]], v.t))
        o = bborrow(self, o, BSTORE)
        nosub = "TypeError: 'NoneType' object does not support item assignment"
        if self.bdecays(o.t, BSTORE):
            self.bstored(o.t, t.kids[1], v.t)
            o = self.bview(o)  # (o[k] = v of the builtin container its class derives from: builtin_bases.py)
        if o.t == "dyn":
            self.dyn_setitem(o, self.expr(t.kids[1], "dyn"), v)  # (by its box's type: dynamic.py)
            return
        if is_list(unopt(o.t)):
            ix = self.ival(t.kids[1], "", True, o, nosub, True)
            o = self.unwrap(o, nosub)
            if inferred_container_item(self, t.kids[0], o.t, v.t) or self.items_remedy(t.kids[0], o.t, v.t):
                return
            self.list_store(o, self.list_hold(v, elem(o.t)), "set", ix.v)
        elif is_dict(unopt(o.t)):
            kv = targs(unopt(o.t))
            kc = self.key_coerce(self.expr(t.kids[1], kv[0]), kv[0])
            ks = self.key_slot(kc)
            o = self.unwrap(o, nosub)
            if inferred_container_item(self, t.kids[0], o.t, v.t) or self.items_remedy(t.kids[0], o.t, v.t):
                return
            self.dict_put(o, kc, ks, self.list_hold(v, kv[1]), kv)  # (a tuple of ints: held, bigints.py)
        elif o.t in self.classes:
            # o[k] = v: o.__setitem__(k, v), once v, o and k are evaluated (a tuple display k in
            # the frame where __setitem__ only reads it: stack_key)
            keyt = self.argtype(o.t, "__setitem__", 1, f"'{tname(o.t)}' object does not support item assignment")
            if self.lookup_key(t.kids[1]) and self.stack_key(o.t, ["__setitem__"]):
                self.stkkey = t.kids[1]
            ik = self.expr(t.kids[1], keyt)
            self.stkkey = self.nokey
            self.notnone(o, nosub)
            if unopt(o.t) == BYTEARRAYC:
                # (a bytearray's index past 64 bits, then its byte, as CPython checks them: bigints.py)
                ik = self.big_index(ik, ik)
                v = self.big_byte(v)
            self.protocol(o, "__setitem__", [ik, v])
        elif is_kw(o.t):
            self.err("changing **kwargs is not supported: copy it to a dict first (d = dict(kwargs))")
        elif self.value_union(o.t) and any(is_list(m) or is_dict(m) for m in umembers(unopt(o.t))):
            self.ustore(o, t, v)  # (the member its tag names: below)
        else:
            self.err(f"'{o.t}' does not support item assignment")
    elif k == "slice":
        bnd: list[str] = []
        ot = unopt(self.target_type(t.kids[0], True)) if len(self.bsubn) > 0 else ""
        if self.bkind(ot) != "" and "?" in self.bbase(ot):
            # (o[a:b] = v, the first items of an object of a class deriving from a bare list: builtin_bases.py)
            vt = self.bbase(v.t) if self.bdecays(v.t, BITER) else unopt(v.t)
            self.bfound(ot, self.ctype("list", [self.iter_elem(vt) if self.iter_elem(vt) != "" else "?"]))
        written: list[Val] = []
        o = self.slice_target(t, bnd, "TypeError: 'NoneType' object does not support item assignment", None, None, written)
        if len(written) > 0:
            self.slice_change(o, bnd, written, v)  # (a bytearray's, or an Any value's by its box)
        else:
            self.slice_store(o, bnd, v)
    elif (k == "tuple" or k == "list") and v.t == "dyn" and not starred_target(t):
        # a, b = x: x's items, all taken (as CPython does) before the first is stored
        self.dyn_object_only("unpacking", [v])
        u = Val(self.rt("pys_dyn_unpack", "ptr", [f"ptr {v.v}", f"i64 {len(t.kids)}"]), "vtuple[dyn]")
        items: list[Val] = [self.from_slot(self.rt("pys_vtuple_get", "i64", [f"ptr {u.v}", f"i64 {i}"]), "dyn") for i in range(len(t.kids))]
        for i in range(len(t.kids)):
            self.assign(t.kids[i], items[i])
    elif k == "tuple" and is_opt(v.t):
        self.assign(t, self.unwrap(v, "TypeError: cannot unpack non-iterable NoneType object"))
    elif k == "tuple" and is_vtuple(v.t):
        self.assign(t, self.list_identity(Val(self.rt("pys_vtuple_list", "ptr", [f"ptr {v.v}"], t=self.ctype("list", [targs(v.t)[0]])), self.ctype("list", [targs(v.t)[0]]))))  # (its items, as a list's)
    elif k == "tuple" and (is_list(v.t) or v.t == "str"):
        # a, b = xs: the length is checked when it runs, as CPython does. CPython takes every
        # item before it stores the first, so where a store may change the list (xs[1], xs[0] =
        # xs, a __setitem__ that empties it, or a nested target whose item's __iter__ does), the
        # items are all read first; a store to a plain name runs no code, so with only those
        # each item is read within the length checked (list_slot)
        size = self.rt("pys_text_len", "i64", [f"ptr {v.v}"]) if v.t == "str" and not self.rtmode else self.list_len(v) if is_list(v.t) else self.mload('int', v.v)
        self.rt("pys_unpack_check", "void", [f"i64 {size}", f"i64 {len(t.kids)}"])
        first = v.t != "str" and not name_targets(t)
        items = []
        for i in range(len(t.kids)):
            if v.t == "str":
                self.assign(t.kids[i], Val(self.rt("pys_str_get", "ptr", [f"ptr {v.v}", f"i64 {i}"]), "str"))
            elif first:
                items.append(self.list_item(v, Val(str(i), "int")) if self.list_id_kind(v.t) != 0 else self.list_value(v, str(i), self.list_slot(v, str(i))))
            else:
                self.assign(t.kids[i], self.list_item(v, Val(str(i), "int")) if self.list_id_kind(v.t) != 0 else self.list_value(v, str(i), self.list_slot(v, str(i))))
        for i in range(len(items)):
            self.assign(t.kids[i], items[i])
    elif k == "tuple" and is_gen(v.t):
        self.gen_unpack(t, v)  # (a, b = g: an item from g for each target)
    elif k == "tuple" and v.t in self.nts:
        # a, b = p: a NamedTuple's fields in order
        fs = self.classes[v.t].fields
        if len(fs) != len(t.kids):
            self.err(f"cannot unpack {short(v.t)} ({len(fs)} fields) into {len(t.kids)} targets")
        self.notnone(v, "TypeError: cannot unpack non-iterable NoneType object")
        for i in range(len(fs)):
            self.assign(t.kids[i], self.getfield(v, self.field(v, fs[i]), fs[i]))
    elif k == "tuple" and v.t == RANGEC:
        # a, b = r: a list of r's numbers, if there are as many as targets, else CPython's
        # ValueError (lib/_pystachy_range.py's _unpack: it takes no more than one too many)
        self.notnone(v, "TypeError: cannot unpack non-iterable NoneType object")
        self.assign(t, self.call_fn(self.funcs[RANGES + "$_unpack"], [], [self.vnode(v), self.vnode(Val(str(len(t.kids)), "int"))]))
    elif k == "tuple" and v.t in self.classes:
        # a, b = o: what o's __iter__ steps through, or the items its iterator object gives
        it = self.obj_iterator(v, "TypeError: cannot unpack non-iterable NoneType object", f"cannot unpack non-iterable {tname(v.t)} object")
        if is_list(it.t):
            self.assign(t, it)
        elif is_gen(it.t):
            self.gen_unpack(t, it)  # (an __iter__ that yields)
        else:
            self.unpack_next(t, it)
    elif k == "tuple":
        if not is_tuple(v.t) or len(targs(v.t)) != len(t.kids):
            self.err(f"cannot unpack {v.t} into {len(t.kids)} targets")
        for i in range(len(t.kids)):
            self.assign(t.kids[i], self.tget(v, i))
    else:
        self.err("cannot assign to this expression")

def gen_slice_target(self, t: Node, bnd: list[str], nosub: str, raw: list[str] | None = None, values: list[Val] | None = None, written: list[Val] | None = None) -> Val:
    # the list that slice t (xs[lo:hi:st]) assigns to or deletes from: xs, then the bounds (into
    # bnd: start, stop and step, see Gen.slice_bound), are evaluated, and xs being None raises
    # nosub. An augmented assignment also keeps the evaluated bounds in raw/values: CPython
    # converts them again at the store, after the RHS has run (a typed list's objects, which
    # their __index__() gives the bounds of: slice_late). Strs and tuples cannot
    # change, and Pystachy has no slice objects for __setitem__
    o = self.bdecay(self.expr(t.kids[0], ""), BSTORE if "assignment" in nosub else BDEL if "deletion" in nosub else BITEM)  # (builtin_bases.py)
    dvs: list[Val] = []
    if o.t == "dyn":
        for j in range(3):
            v = self.expr(t.kids[j + 1], "") if j + 1 < len(t.kids) and t.kids[j + 1].kind != "omit" else Val("null", "None")
            dvs.append(self.dyn_box(v))
            bnd.append(f"?{j}")
        if raw is not None:
            raw.extend(bnd)
        if values is not None:
            values.extend(dvs)
        operation = 0 if "subscriptable" in nosub else 2 if "deletion" in nosub else 1
        if written is not None and operation > 0 and BYTEARRAYC in self.classes:
            return dyn_bytearray_slice(self, o, bnd, dvs, written, operation)
        self.rt("pys_dyn_list_check", "void", [f"ptr {o.v}", f"i64 {operation}"])
        self.slice_dyn(bnd, dvs)
        return o
    if written is not None and unopt(o.t) == BYTEARRAYC:
        # a bytearray's slice: its bounds as written (into written), for lib/_pystachy_bytearray.py's
        # _setslice or _delslice, which the caller calls
        written.extend(self.slice_written(t.kids[1:]))
        o = self.unwrap(o, nosub)
        self.notnone(o, nosub)  # (a class's value may be None: unwrap tests an optional's box only)
        return o
    bnd.append(self.slice_bound(t.kids[1], dvs))
    bnd.append(self.slice_bound(t.kids[2], dvs))
    bnd.append(self.slice_step(t.kids[3], dvs) if len(t.kids) == 4 else "1")
    o = self.unwrap(o, nosub)
    if is_list(o.t):
        if raw is not None:
            raw.extend(bnd)
        if values is not None:
            values.extend(dvs)
        self.slice_dyn(bnd, dvs)  # (bounds that are Any values: converted now, as CPython does)
        return o
    what = "deletion" if "deletion" in nosub else "assignment"
    m = "__delitem__" if what == "deletion" else "__setitem__"
    if o.t in self.classes and o.t not in self.nts and m in self.classes[o.t].methods:
        self.err(f"slicing an object is not supported: {short(o.t)}.{m} would take a slice object, which Pystachy does not have")
    if is_dict(o.t):
        self.err("a slice as a dict key is not supported")
    self.err(f"'{tname(o.t)}' object does not support item {what}")
    return o

def dyn_bytearray_slice(self, o: Val, bnd: list[str], dvs: list[Val], written: list[Val], operation: int) -> Val:
    # the bounds dvs of a slice of Any value o that is assigned to or deleted, in a program that has
    # bytearrays (slice_target): a bytearray's as written, converted as CPython's PySlice_Unpack
    # converts them (the step first, then start and stop: written_bound), into written; a list's as
    # before (pys_dyn_list_check, slice_dyn), into bnd. written[3] is the test of o's box, by which
    # slice_change stores or deletes, and written[4:] are the bounds as evaluated; the other kind's
    # bounds are values it does not read
    isba = self.dyn_test(o, [BYTEARRAYC])
    ba = self.label()
    lst = self.label()
    end = self.label()
    self.cbr(isba, ba, lst)
    self.place(ba)
    st = written_bound(self, dvs[2], False)
    lo = written_bound(self, dvs[0], True)
    hi = written_bound(self, dvs[1], True)
    fromba = self.cur
    self.br(end)
    self.place(lst)
    self.rt("pys_dyn_list_check", "void", [f"ptr {o.v}", f"i64 {operation}"])
    self.slice_dyn(bnd, dvs)
    fromlst = self.cur
    self.br(end)
    self.place(end)
    for w in [lo, hi, st]:
        pw = Ins("phi", "opt[int]", "")
        self.incoming(pw, w.v, fromba)
        self.incoming(pw, "null", fromlst)
        written.append(Val(self.phi(pw), "opt[int]"))
    for j in range(3):
        pb = Ins("phi", "int", "")
        self.incoming(pb, "1" if j == 2 else "0", fromba)  # (a step of 1, which slice_check passes)
        self.incoming(pb, bnd[j], fromlst)
        bnd[j] = self.phi(pb)
    written.append(Val(isba, "bool"))
    written.extend(dvs)  # (as evaluated, which a bytearray's store converts again: bytearray_slice_set)
    return o

def gen_slice_change(self, o: Val, bnd: list[str], written: list[Val], v: Val | None) -> None:
    # o[lo:hi:st] = v, or del o[lo:hi:st] where v is None, once slice_target has evaluated o and the
    # bounds (written, as a bytearray's methods take them): a bytearray's _setslice or _delslice; an
    # Any o's by its box's type (written[3]: dyn_bytearray_slice), a list's store or deletion else
    if len(written) == 3:
        if v is None:
            self.protocol(o, "_delslice", written)
        else:
            self.protocol(o, "_setslice", written + [v])
        return
    ba = self.label()
    lst = self.label()
    end = self.label()
    self.cbr(written[3].v, ba, lst)
    self.place(ba)
    x = self.dyn_payload(o, BYTEARRAYC)
    if v is None:
        self.protocol(x, "_delslice", written[:3])
        if not self.term:
            self.br(end)
    else:
        bytearray_slice_set(self, x, written, v, end)
    self.place(lst)
    if v is None:
        self.rt("pys_dyn_list_del_slice", "void", [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}", f"i64 {bnd[2]}"])
    else:
        self.slice_store(o, bnd, v)
    if not self.term:
        self.br(end)
    self.place(end)

def bytearray_slice_set(self, x: Val, written: list[Val], v: Val, end: str) -> None:
    # x[lo:hi:st] = v for a bytearray x held in Any (slice_change), every path then to end, as
    # CPython's bytearray_ass_subscript assigns: another bytearray's bytes by the bounds as converted
    # (written[:3]); any other value, x itself too, copied first (bytearray(v), every byte checked)
    # and the bounds converted only then again (its recursive call, which calls a bound's
    # __index__() a second time: bytearray_rebound), so that those calls change no byte assigned
    if v.t != "dyn" and v.t != BYTEARRAYC:
        v = self.unwrap(v, "TypeError: cannot convert 'NoneType' object to bytearray")
    other = self.label() if v.t == "dyn" else ""
    if v.t == BYTEARRAYC or v.t == "dyn":
        y = v
        if v.t == "dyn":
            held = self.label()
            self.cbr(self.dyn_test(v, [BYTEARRAYC]), held, other)
            self.place(held)
            y = self.dyn_payload(v, BYTEARRAYC)
        direct = self.label()
        itself = self.label()
        self.cbr(self.ptr_cmp("==", y, x).v, itself, direct)
        self.place(direct)
        self.protocol(x, "_setslice", written[:3] + [y])
        self.br(end)
        self.place(itself)
        copied = self.protocol(x, "copy", [])  # (before the bounds' calls, which may change x)
        self.protocol(x, "_setslice", bytearray_rebound(self, written) + [copied])
        self.br(end)
        if other == "":
            return
        self.place(other)
    items = bytearray_slice_value(self, v)
    if not self.term:
        self.protocol(x, "_setslice", bytearray_rebound(self, written) + [items])
    if not self.term:
        self.br(end)

def bytearray_rebound(self, written: list[Val]) -> list[Val]:
    # the bounds of a bytearray's slice converted again from their values as evaluated (written[4:],
    # dyn_bytearray_slice), in CPython's order: the step, then start and stop
    st = written_bound(self, written[6], False)
    lo = written_bound(self, written[4], True)
    hi = written_bound(self, written[5], True)
    return [lo, hi, st]

def gen_slice_check(self, step: str) -> None:
    # a slice's step that is 0 raises CPython's ValueError, here before code that would run later
    if step.startswith("%") or step == "0":
        self.guard(self.num_cmp('==', Val(step, "int"), Val('0', "int")).v, "ValueError: slice step cannot be zero")

def dyn_slice_source(self, v: Val) -> Val:
    # v assigned to a slice of an Any value: its items, as an Any value's list (the slice_source
    # dispatcher's), each boxed as it is
    v = self.unwrap(v, "TypeError: must assign iterable to extended slice")
    if self.dyn_boxable(v.t) != "":
        if v.t == "bytes":
            v = Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")
        elif not is_list(v.t):
            v = self.as_list(v, "slice")
        # Copy source slots, boxing each supported item with its own layout.
        # An unsupported item still fails only when the source actually holds one.
        if is_list(v.t) and self.dyn_boxable(self.rec_type(elem(v.t))) == "":
            v = boxed_list_items(self, [v])
        else:
            v = self.dyn_fresh(v)
    v = self.dyn_box(v)
    return self.dyn_call(self.dyn_dispatcher("slice_source", ["dyn"], "dyn", ""), [v])

def bytearray_slice_value(self, v: Val) -> Val:
    # v (not a bytearray) assigned to a slice of a bytearray held in Any, as CPython's
    # bytearray_ass_subscript copies it before it converts the bounds again (bytearray(v):
    # PyByteArray_FromObject), whatever v's type (so that no program the list's case compiles for
    # fails to compile for this one): a bytes as it is; a list of ints, or one of items a box can
    # hold, read item by item, each checked to be a byte (bytearray_bytes); a str or a number, as
    # CPython's PyNumber_Check takes one (an object of a class with __index__, __int__ or
    # __float__ too, also one that can be iterated: number_type), CPython's TypeError; None, or an
    # object of a class that cannot be iterated, its "cannot convert" TypeError; another value's
    # items one at a time (bytearray_items). An Any value that holds a bytearray is taken by the
    # caller (slice_change)
    if v.t == "bytes":
        return v
    if v.t == "list[int]" or (is_list(v.t) and self.dyn_boxable(v.t) != "" and self.dyn_boxable(self.rec_type(elem(v.t))) == ""):
        return bytearray_bytes(self, v)  # (a list no box can hold as it is: read as it changes)
    if v.t == "str" or number_type(self, v.t):
        self.raise_("TypeError", self.sconst("can assign only bytes, buffers, or iterables of ints in range(0, 256)"))
        return Val("undef", "list[int]")
    if v.t == "None" or (v.t in self.classes and "__iter__" not in self.classes[v.t].methods and "__getitem__" not in self.classes[v.t].methods):
        self.raise_("TypeError", self.sconst(f"cannot convert '{tname(v.t)}' object to bytearray"))
        return Val("undef", "list[int]")
    if is_union(v.t) and self.dyn_boxable(v.t) == "":
        v = self.dyn_box(v)  # (a union's value by its member, as an Any value's: below)
    if v.t == "dyn":
        self.guard(self.dyn_test(v, ["str"]), "TypeError: can assign only bytes, buffers, or iterables of ints in range(0, 256)")
        self.guard(dyn_number(self, v), "TypeError: can assign only bytes, buffers, or iterables of ints in range(0, 256)")
        self.guard(self.dyn_test(v, ["None"]), "TypeError: cannot convert 'NoneType' object to bytearray")
    return bytearray_items(self, v)

def bytearray_items(self, v: Val) -> Val:
    # the bytes of iterable v as a new list[int], as CPython's bytearray(v) takes them: its items
    # one at a time, each by its __index__() (TypeError: 'str' object cannot be interpreted as an
    # integer) and checked to be a byte (ValueError) before the next is asked for. A typed v is
    # boxed first (which does not resume a generator: dyn_type); a dict or a set that cannot be an
    # Any value read from itself as it changes (bytearray_walk); another value that cannot be one
    # made a list first, as dyn_slice_source makes it (a dict's or a set's whose keys no box can
    # hold as well, its size checked before each next item, as CPython's iterator checks it)
    if v.t != "dyn" and self.dyn_boxable(v.t) != "" and (is_dict(v.t) or is_set(v.t)) and self.dyn_boxable(self.rec_type(targs(v.t)[0] if is_dict(v.t) else selem(v.t))) == "":
        return bytearray_walk(self, v)
    sized = Val("", "")
    if v.t != "dyn":
        if self.dyn_boxable(v.t) != "":
            if is_dict(v.t) or is_set(v.t):
                sized = v
            if not is_list(v.t):
                v = self.as_list(v, "slice")
            if is_list(v.t) and self.dyn_boxable(self.rec_type(elem(v.t))) == "":
                v = boxed_list_items(self, [v])
            else:
                v = self.dyn_fresh(v)
        v = self.dyn_box(v)
    it = Val(self.rt("pys_dyn_iter", "ptr", [f"ptr {v.v}"]), "dyniter")  # (as the slice_source dispatcher, no module's code)
    result = Val(self.rt("pys_list_new", "ptr", ["i64 0"], t="list[int]"), "list[int]")
    size = self.mload("int", sized.v) if sized.v != "" else ""
    head = self.label()
    body = self.label()
    end = self.label()
    self.br(head)
    self.place(head)
    if sized.v != "":
        # (an item's __index__() that added to or removed from the dict or set: CPython's
        # RuntimeError, at the next item it asks for)
        changed = self.num_cmp("!=", Val(self.mload("int", sized.v), "int"), Val(size, "int")).v
        self.guard(changed, "RuntimeError: dictionary changed size during iteration" if is_dict(sized.t) else "RuntimeError: Set changed size during iteration")
    item = Val(self.rt("pys_dyn_next", "ptr", [f"ptr {it.v}"]), "dyn")
    self.cbr(self.ptr_cmp("==", item, Val("null", "dyn")).v, end, body)
    self.place(body)
    x = bytearray_byte(self, self.dyn_index(item, "TypeError: 'NoneType' object cannot be interpreted as an integer", True))
    self.list_store(result, x, "append")
    self.br(head)
    self.place(end)
    return result

def bytearray_walk(self, v: Val) -> Val:
    # the bytes of dict v's keys or set v's elements as a new list[int], read as CPython's
    # iterators read them (dict_keyiterator, set_iterator: lib/_pystachy_iterators.py): entry by
    # entry from v as it is then, its size checked before each (RuntimeError), and no more of a
    # dict's keys than it had ("dictionary keys changed during iteration"); each boxed and
    # converted as bytearray_items converts an item, which may change v
    result = Val(self.rt("pys_list_new", "ptr", ["i64 0"], t="list[int]"), "list[int]")
    used = self.mload("int", v.v)
    at = self.alloca("int", "")
    self.mstore("int", "0", at)
    count = self.alloca("int", "")
    self.mstore("int", "0", count)
    head = self.label()
    body = self.label()
    end = self.label()
    self.br(head)
    self.place(head)
    changed = self.num_cmp("!=", Val(self.mload("int", v.v), "int"), Val(used, "int")).v
    self.guard(changed, "RuntimeError: dictionary changed size during iteration" if is_dict(v.t) else "RuntimeError: Set changed size during iteration")
    a = self.mload("int", at)
    if is_dict(v.t):
        j = self.rt("pys_dict_next", "i64", [f"ptr {v.v}", f"i64 {a}", f"i64 {used}", "i64 -1"])
    else:
        j = self.rt("pys_set_next", "i64", [f"ptr {v.v}", f"i64 {a}", f"i64 {used}"])
    self.cbr(self.num_cmp("<", Val(j, "int"), Val("0", "int")).v, end, body)
    self.place(body)
    if is_dict(v.t):
        c = self.mload("int", count)
        self.guard(self.num_cmp(">=", Val(c, "int"), Val(used, "int")).v, "RuntimeError: dictionary keys changed during iteration")
        self.mstore("int", self.scalar("add", [Val(c, "int"), Val("1", "int")]), count)
    self.mstore("int", self.scalar("add", [Val(j, "int"), Val("1", "int")]), at)
    key = self.dict_key(v, j) if is_dict(v.t) else self.set_value(v, j)
    x = bytearray_byte(self, self.dyn_index(self.dyn_box(key), "TypeError: 'NoneType' object cannot be interpreted as an integer", True))
    self.list_store(result, x, "append")
    self.br(head)
    self.place(end)
    return result

def bytearray_bytes(self, items: Val) -> Val:
    # the bytes of list items as a new list[int], as CPython's bytearray takes a list's items: in
    # order, each read only when it is converted (an int as it is, any other item boxed and
    # converted by its __index__(), which may change the list) and checked to be a byte
    # (ValueError), the list's length read again after each
    result = Val(self.rt("pys_list_new", "ptr", ["i64 0"], t="list[int]"), "list[int]")
    ctr = self.alloca("int", "")
    self.mstore("int", "0", ctr)
    head = self.label()
    body = self.label()
    end = self.label()
    self.br(head)
    self.place(head)
    i = self.mload("int", ctr)
    self.cbr(self.num_cmp("<", Val(i, "int"), Val(self.mload("int", items.v), "int")).v, body, end)
    self.place(body)
    item = self.list_item(items, Val(i, "int"), True)
    if item.t != "int" and item.t != BIG:
        item = self.dyn_index(self.dyn_box(item), "TypeError: 'NoneType' object cannot be interpreted as an integer", True)
    x = bytearray_byte(self, item)
    self.list_store(result, x, "append")
    self.mstore("int", self.scalar("add", [Val(i, "int"), Val("1", "int")]), ctr)
    self.br(head)
    self.place(end)
    return result

def gen_slice_store(self, o: Val, bnd: list[str], v: Val) -> None:
    # o[lo:hi:st] = v for list o and its slice's bounds bnd (slice_target): v's items, taken as
    # CPython's PySequence_Fast takes them (a list as it is, which the runtime copies first where
    # it is o itself; any other iterable's by iterating it, see as_list) once the step is checked
    st = bnd[2]
    if v.t == "dyn" and o.t in ["list[int]", "list[dyn]"]:
        o = self.dyn_box(o)  # use checked slice replacement for an Any iterable
    if o.t == "dyn":
        self.slice_check(st)
        v = dyn_slice_source(self, v)
        self.rt("pys_dyn_list_set_slice", "void", [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}", f"i64 {st}", f"ptr {v.v}"])
        return
    if not is_list(v.t):
        self.slice_check(st)  # (before None raises, __iter__ runs or a file is consumed)
    v = self.unwrap(v, "TypeError: must assign iterable to extended slice")  # (CPython 3.13's, for any step)
    if v.t == "str":
        v = Val(self.rt("pys_str_list", "ptr", [f"ptr {v.v}"]), "list[str]")
    elif v.t == "bytes":
        v = Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")
    elif v.t == "tuple[]":
        v = Val(self.rt("pys_list_new", "ptr", ["i64 0"], t=o.t if is_list(o.t) else ""), o.t)  # (() and [] have no item to type)
    elif not is_list(v.t):
        v = self.as_list(v, "slice")
    if not is_list(v.t):
        self.err(f"must assign iterable to extended slice, not {typestr(v.t)}")
    if v.t != o.t and self.widens_items(v.t, o.t):
        v = Val(v.v, o.t)  # (its items are copied: a list[str] into a list[str | None], as extend())
    v = self.coerce(v, o.t)
    self.rt("pys_list_set_slice", "void", [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}", f"i64 {st}", f"ptr {v.v}"])

def slice_takes_iterator(self, o: Node, g: Node) -> bool:
    # whether o[a:b] = g, an iterator call, map() or a generator expression, gives o's store the
    # iterator itself (slice_iterator) rather than a list of its items (slice_assign): a
    # bytearray's, whose _setslice stops at its first item that is not a byte, as CPython's
    # bytearray(v) does, and an Any value's where the program has bytearrays (bytearray_items takes
    # the items one at a time). An Any value's map() or filter() is taken whole, as before: the
    # function it evaluates now cannot be held by a generator (a deviation, tests/deviations)
    t = unopt(self.target_type(o, True))
    if t == BYTEARRAYC:
        return True
    if BYTEARRAYC not in self.classes or is_list(t):
        return False
    if t == "":
        t = unopt(self.dry(o))
    return t == BYTEARRAYC or (t == "dyn" and not self.is_mapcall(g))

def slice_iterator(self, g: Node) -> Node:
    # g assigned to a slice whose store takes the iterator itself (slice_takes_iterator), as the
    # value to evaluate: range(), reversed(), enumerate() or zip() as (x for x in it), which makes
    # it as CPython does, now, as that generator's first iterable; anything else as it is
    if self.iterator_call(g):
        return mk("listcomp", "gen", g.line, [mk("name", "__item", g.line, []), made_var("__item", g.line), g])
    return g

def gen_slice_assign(self, t: Node, g: Node) -> None:
    # t[lo:hi:st] = g, an iterator call (range(), zip(), ...), map(), filter() or a generator
    # expression, as CPython runs it: its iterator is made, then the target and the bounds are
    # evaluated (and None or a step of 0 raises), then its items are taken
    arg = IterArg(t)
    arg.split = self.label()
    v = self.consume(g, self.target_type(t), arg)
    back = self.label()
    self.br(back)
    self.place(arg.split)
    bnd: list[str] = []
    written: list[Val] = []
    o = self.slice_target(t, bnd, "TypeError: 'NoneType' object does not support item assignment", None, None, written)
    if len(bnd) == 3:
        self.slice_check(bnd[2])  # (a typed bytearray's bounds are its _setslice's: slice_target)
    self.br(arg.trav)
    self.place(back)
    if len(written) > 0:
        self.slice_change(o, bnd, written, v)  # (an Any value's by its box: a bytearray's or a list's)
    else:
        self.slice_store(o, bnd, v)
def gen_walrus(self, n: Node, want: str) -> Val:
    # (x := v): v, assigned to x as x = v assigns it, in the function or module code around the
    # expression (also from a comprehension, as PEP 572 has it); its value is v. While dry()
    # types an expression from further on, nothing is assigned
    e = n.kids[0]
    if self.drying > 0:
        return self.expr(e, want)
    t = mk("name", n.s, n.line, [])
    tt = self.target_type(t)
    if self.empty_of(e) != "" and (tt == "" or "?" in tt):
        v = self.empty(self.empty_of(e), n.s)
    else:
        v = self.expr(e, tt if tt != "" else want)
    self.assign(t, v)
    if n.s in self.idbox and n.s not in self.compvars and numeric_identity(v.t):
        # The expression and its target are the same new binding. Keep it lazy:
        # materializing here would allocate even for a scalar-only consumer.
        return self.load_name(n.s)
    return v

def gen_star_assign(self, t: Node, v: Val) -> None:
    # a, *b, c = v: as CPython's UNPACK_EX, the items before the star, a new list of the rest and
    # the items after the star taken from its end (too few raises ValueError), all before the
    # first store; then each target in order, the starred one that list. A tuple's items are
    # known here: the starred list is a display of those its type gives
    s = 0
    while t.kids[s].kind != "starred":
        s += 1
    after = len(t.kids) - s - 1
    star = t.kids[s].kids[0]
    v = self.unwrap(v, "TypeError: cannot unpack non-iterable NoneType object")
    if v.t in self.nts:
        self.notnone(v, "TypeError: cannot unpack non-iterable NoneType object")
        v = self.ntup(v, True)
    items: list[Val] = []
    if is_tuple(v.t):
        n = len(targs(v.t))
        if n < s + after:
            self.err(f"cannot unpack {v.t} into {s + after} or more targets")
        vals = [self.tget(v, i) for i in range(n)]
        want = self.target_type(star)
        ts = targs(v.t)
        if n == s + after and (want == "" or "?" in want) and n > 0 and all(x == ts[0] for x in ts):
            want = self.ctype("list", [ts[0]])  # (none left for it: a list of the type of the items, as of a list's)
        mid: list[str] = []
        j = ts[s] if n > s + after else ""
        for x in ts[s : n - after]:
            j = self.join(j, x) if j != "" else ""
            if x not in mid:
                mid.append(x)
        if (want == "" or "?" in want) and len(mid) > 1 and j == "":
            # (items of types no one type holds: as a list display of them, it needs list[A | B])
            who = star.s if star.kind == "name" else "x"
            self.err(f"cannot infer the type of starred target '{who}', a list of {' and '.join([typestr(x) for x in mid])} items; annotate it ({who}: list[{' | '.join([typestr(x) for x in mid])}])")
        if n == s + after and star.kind == "name" and (want == "" or "?" in want):
            rest = self.empty("list", star.s)  # (as star = [] would be)
        else:
            rest = self.expr(mk("list", "", t.line, [self.vnode(x) for x in vals[s : n - after]]), want)
        items = vals[:s] + [rest] + vals[n - after :]
    else:
        if v.t in self.classes:
            xs = self.obj_iterator(v, "TypeError: cannot unpack non-iterable NoneType object", f"cannot unpack non-iterable {tname(v.t)} object")
            if is_gen(xs.t):
                xs = self.gen_list(xs, "")  # (an __iter__ that yields: all its items, as list() takes them)
            if not is_list(xs.t):
                # (UNPACK_EX takes list() of the iterator, which calls iter() of it again)
                xs = self.obj_iterator(xs, "", f"'{tname(xs.t)}' object is not iterable")
            xs = xs if is_list(xs.t) else self.drain(xs)
        elif v.t == "str":
            xs = Val(self.rt("pys_str_list", "ptr", [f"ptr {v.v}"]), "list[str]")
        elif v.t == "bytes":
            xs = Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")
        else:
            xs = self.as_list(v, "unpack")
        if not is_list(xs.t):
            self.err(f"cannot unpack non-iterable {tname(v.t)} object")
        size = self.list_len(xs)
        self.rt("pys_unpack_ex_check", "void", [f"i64 {size}", f"i64 {s + after}"])
        for i in range(s):
            items.append(self.list_item(xs, Val(str(i), "int")) if self.list_id_kind(xs.t) != 0 else self.list_value(xs, str(i), self.list_slot(xs, str(i))))
        end = self.scalar('sub', [Val(size, 'int'), Val(str(after), 'int')])
        items.append(Val(self.rt("pys_list_slice", "ptr", [f"ptr {xs.v}", f"i64 {s}", f"i64 {end}"]), xs.t))
        for i in range(after):
            at = self.scalar('add', [Val(end, 'int'), Val(str(i), 'int')])
            items.append(self.list_item(xs, Val(at, "int")) if self.list_id_kind(xs.t) != 0 else self.list_value(xs, at, self.list_slot(xs, at)))
    for i in range(len(t.kids)):
        self.assign(star if i == s else t.kids[i], items[i])
def gen_list_slot(self, o: Val, i: str) -> str:
    # the slot of list o at index i, which a check of its length since it last changed keeps in
    # range (unpacking's: no code runs between, as only plain-name stores or none come before
    # the read): an inline list.load, as listget makes of a
    # list.get, without a bounds check (each one an exit from a loop, which costs clang -O2 time)
    read = Ins("list.load", "*" + elem(o.t), "")
    read.a = [o, Val(i, "int")]
    self.put(read, 4)
    return tmpname(read.r[0])

def gen_unpack_next(self, t: Node, it: Val) -> None:
    # a, b = o of an object whose __iter__ returns iterator object it: an item from __next__ for
    # each target, then one more call, which must raise StopIteration (else there are too many
    # values); CPython takes them all before it stores the first
    n = len(t.kids)
    c = self.stop_catch()
    got = self.alloca("int", "")
    items: list[Val] = []
    for i in range(n + 1):
        self.mstore('int', str(i), got)
        v = self.next_in(it, c)
        self.place(self.label())
        if i == n:
            self.raise_("ValueError", self.sconst(f"too many values to unpack (expected {n})"))
        elif v.t == "None":
            items.append(v)
        else:
            # (in a slot: the landing block, where they are stored, follows every call)
            sl = self.alloca(v.t, "")
            self.mstore(v.t, v.v, sl)
            items.append(Val(sl, v.t))
    stop = self.label()
    self.stop_landing(c, stop)
    self.place(stop)
    g = Val(self.mload('int', got), "int")
    few = self.label()
    ok = self.label()
    self.cbr(self.num_cmp('<', g, Val(str(n), "int")).v, few, ok)
    self.place(few)
    msg = self.cat(self.cat(Val(self.sconst(f"not enough values to unpack (expected {n}, got "), "str"), self.to_str(g)), Val(self.sconst(")"), "str"))
    self.raise_("ValueError", msg.v)
    self.place(ok)
    for i in range(n):
        self.assign(t.kids[i], items[i] if items[i].t == "None" else Val(self.mload(items[i].t, items[i].v), items[i].t))

# ---- functions and the module
