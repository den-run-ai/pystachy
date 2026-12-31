"""Expressions component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.builtin_bases import BARITH, BCMP, BIN, BITEM, BITER, BREV, BSETARITH, BTRUTH, bborrow, bfamily, bopen, bparameter, bset
from src.pystachy_compiler.utils import is_union, umembers
from src.pystachy_compiler.bigints import TSLOT_BIG, big_tree, big_viewable, held, narrow_type, narrows, search_type
from src.pystachy_compiler.analysis import collect, comp_shared, comp_unbound, comp_vars, constant_writes, deleted, kept_remainder, key_reads, local_names, number_rows, only_none, stack_aliases, stack_kept, walrus_changes, walrus_names, walrus_sources, binds_count
from src.pystachy_compiler.coroutines import suspends
from src.pystachy_compiler.diagnostics import DYNPRAGMA, LINES, NONEUSES, STRICT, dynamic_program, int_lists, shown, stub_key, where
from src.pystachy_compiler.dynamic import boxed_list_items, comparison_builtin, dyn_dict_pair, dyn_dried, dyn_holds_none, dyn_key_hash, dyn_memo, dyn_memo_of, dyn_narrowing, dyn_xmap, comparison_container_pair, comparison_invalid, comparison_property_type
from src.pystachy_compiler.frames import FmtArgs, IterArg
from src.pystachy_compiler.variables import join_attempt
from src.pystachy_compiler.ir import Data, Ins, Loop, Val, tmpname, one_num
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.names import ENUMCLASSES, NESTED, own_name, owner, short
from src.pystachy_compiler.patterns import pattern_expr, pattern_static
from src.pystachy_compiler.reflection import VARS_USES, enum_type_of, has_hook, hook_missing, hook_of, hook_read, hook_reads, refl_annotated, refl_body, refl_fold, refl_reflective
from src.pystachy_compiler.specs import (
    ARITH_OPS,
    ABC_BASES,
    ABC_METHODS,
    ABC_NOMINAL,
    ABC_TYPING,
    BIG,
    BIGOPT,
    PERCENT,
    STR_HEADER_SIZE,
    CHECKED,
    DUNDER,
    FOPS,
    FRT,
    GALIASSUB,
    FILE_ATTRS,
    HASATTR,
    ICMP,
    IFACE_BOUND,
    IOPS,
    IRT,
    ITERS,
    MODATTRS,
    HELD,
    NONEVAR,
    COMPLEXC,
    COMPLEXS,
    EMPTYFS,
    OBJECTC,
    ORDOP,
    PYBUILTINS,
    BYTEARRAYC,
    BYTEARRAYS,
    CABCS,
    RANGEC,
    RTPTR,
    RANGES,
    REFL,
    STUB,
    TYPE_SIZE,
    TYPING,
    UNARY,
    UNSUPPORTED,
    is_excname,
)
from src.pystachy_compiler.syntax import Node, async_genexp, comp_names, has_kind, made_var, mk, names_in
from src.pystachy_compiler.union_arithmetic import unarith
from src.pystachy_compiler.unions import field_value, match_subject_fact
from src.pystachy_compiler.utils import (
    coro_is,
    holds_dyn,
    holds_no_object,
    packed_item,
    is_clsval,
    clsof,
    opaque_class,
    atomic_dict,
    atomic_list,
    bool_for_int,
    clone,
    contains_typed_vtuple,
    disjoint_sets,
    typed_choice,
    elem,
    fbits,
    fconst,
    fmt_index,
    folds,
    folded_int,
    int_fits,
    is_callable,
    is_const,
    is_aset,
    is_dict,
    is_fn,
    is_fset,
    is_coro,
    is_gen,
    is_kw,
    is_list,
    is_opt,
    is_set,
    is_sopt,
    is_super,
    is_tuple,
    is_vtuple,
    kw_names,
    kw_types,
    lib_file,
    lib_source,
    lt,
    none_key,
    nones,
    nonetest,
    numeric_identity,
    plain_args,
    runtime_format,
    same_kind,
    selem,
    slice_items,
    stack_keyed,
    takes_self,
    targs,
    hislot,
    tname,
    tslots,
    tuple_literal,
    typestr,
    unopt,
)

# the kinds of the nodes that gen_expr compiles as a match statement's patterns: a module's dict,
# not a list that each call of gen_expr made (#1181)
MATCHKINDS: dict[str, bool] = {"matchbind": True, "matchconst": True, "matchvalue": True, "matchseq": True, "matchstar": True,
                               "matchidx": True, "matchclass": True, "matchfield": True, "matchmap": True, "matchkey": True,
                               "matchunsupported": True}


# What an error says of a list or dict display whose items no one type holds, nor a union the
# compiler infers, in a module that does not compile Any as a dynamic type ({}: its items or values)
MIXED = "this {} have no one type: annotate the display with a union of their types where one holds them, or add '" + DYNPRAGMA + "' before the module's code to hold them as Any values"


def gen_narrows(self, n: Node, truth: bool, out: dict[str, str]) -> None:
    # the locals that test n narrows when its value is truth, as mypy narrows them, and the type
    # each then holds: an optional one is not None (x, x is not None, x != None, isinstance(x,
    # T)), a union holds a value of the types isinstance(x, T) names, or of the others; an
    # ordinary class local is a tested subclass; and not/and/or of those
    if not self.anyopt:
        return
    k = n.kind
    if k == "unary" and n.s == "not":
        self.narrows(n.kids[0], not truth, out)
    elif k == "boolop" and (n.s == "and") == truth:
        self.narrows(n.kids[0], truth, out)
        w: dict[str, bool] = {}
        walrus_names(n.kids[1], w)
        for nm in w:
            out.pop(nm, "")  # (the right operand binds it again)
        self.narrows(n.kids[1], truth, out)
    elif (k == "name" or k == "walrus") and truth and self.narrowable(n.s):
        out[n.s] = unopt(out[n.s] if n.s in out else self.now_type(n.s))  # (x, or (x := v): what x holds now)
    elif k == "cmp" and n.kids[1].kind == "None" and (n.kids[0].kind == "name" or n.kids[0].kind == "walrus") and (n.s == "is not" or n.s == "!=" or n.s == "is" or n.s == "==") and self.narrowable(n.kids[0].s):
        if (n.s == "is not" or n.s == "!=") == truth:
            nm = n.kids[0].s
            out[nm] = unopt(out[nm] if nm in out else self.now_type(nm))
    elif k == "call" and len(n.kids) == 3 and n.kids[0].kind == "name" and n.kids[0].s == "isinstance" and (n.kids[1].kind == "name" or n.kids[1].kind == "walrus") and self.narrowable(n.kids[1].s):
        nm = n.kids[1].s
        t = out[nm] if nm in out else self.now_type(nm)
        if self.bound("isinstance"):
            return
        if is_union(unopt(t)):
            nt = self.isinst_narrow(t, n.kids[2], truth)
            if nt != "":
                out[nm] = nt
        elif t == "dyn" or t == "dyn[int]" or t == "dyn[tested]":
            nt = self.dyn_narrow_type(n.kids[2], truth)  # (its box's payload, read as that type: dynamic.py)
            if nt != "":
                out[nm] = nt
        elif truth and self.is_iface(t):
            nt = self.iface_narrow(n.kids[2])  # (its object, which the test proved of that class: interfaces.py)
            if nt != "":
                out[nm] = nt
        elif truth and t in self.classes and self.classes[t].tag > 0 and n.kids[2].kind == "name" and n.kids[2].s in self.classes and n.kids[2].s not in self.ltype and (self.derives(n.kids[2].s, t) or n.kids[2].s in self.classes[t].overlaps):
            # The runtime class check proved this pointer has the derived layout. Keep
            # the declared storage type, and refine only reads on this control-flow path.
            out[nm] = n.kids[2].s
        elif truth and t in self.classes and self.classes[t].tag > 0 and n.kids[2].kind == "tuple" and len(n.kids[2].kids) > 0:
            # isinstance(x, (A, B)) of classes derived from x's: one of them (#1325). One that
            # derives from another is that one's; a single class narrows as above, more to their
            # union, whose reads box the object as the member its class is (narrow_val). A union
            # does not do all that its classes' base does (x == y, hash(x), a base-typed store), so
            # the narrowing is an attempt that any error in its function declines (xtry, Rejoin):
            # the next pass compiles the function as it did without it
            ms: list[str] = []
            for c in n.kids[2].kids:
                if c.kind != "name" or c.s not in self.classes or c.s in self.ltype or self.classes[c.s].tag <= 0 or self.classes[c.s].exc != "" or not (self.derives(c.s, t) or c.s in self.classes[t].overlaps):
                    return
                if c.s not in ms:
                    ms.append(c.s)
            ms = [c for c in ms if len([b for b in ms if b != c and self.derives(c, b)]) == 0]
            if len(ms) == 1:
                out[nm] = ms[0]
                return
            u = self.union_type(ms)
            attempt = f"narrow:{self.fnkey(self.curfn)}:{n.line}:{nm}:{u}"
            if u.startswith("!") or self.is_declined(attempt) or self.curfn.infer or self.curfn.ret == "" or self.modlevel or (dynamic_program() and self.xtry != "" and not self.xtry.startswith("narrow:")):
                # (nor where a return it infers could take the union to code outside the attempt,
                # nor, in a program that opts in to dynamic Any, inside another attempt, whose
                # error must decline that attempt)
                return
            if not self.is_wanted(attempt):
                # (only where the function does not compile without it, x as the classes' base:
                # err asks for the union then, and the next pass narrows. A program that compiles
                # without it keeps that code, whose reads box nothing, see #1379)
                self.ncand[attempt] = True
                return
            out[nm] = u
            self.xtry = attempt
        elif self.isinst(t, n.kids[2]) == (-2 if truth else -3):
            out[nm] = unopt(t)
    elif k == "call" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s == "callable" and n.kids[1].kind == "name" and self.narrowable(n.kids[1].s) and not self.bound("callable"):
        nm = n.kids[1].s
        t = out[nm] if nm in out else self.now_type(nm)
        nt = self.callable_narrow(t, truth) if is_union(unopt(t)) else ""
        if nt != "":
            out[nm] = nt  # (a union's Callable member, or the others)
    elif k == "matchclass" and truth:
        # A class pattern that matched a Protocol subject proved its object of that class, as
        # isinstance() does: the subject's, and the local it was read from where no earlier case
        # may have bound that again (=NAME, mark_alias), or the attribute path or module
        # variable, while nothing can have stored it since the subject's read (match_subject:
        # its fact, which a call or a store voids, as isinstance()'s of an attribute). A value
        # of the class does not go where one of the Protocol did ([p, q] with q another Reader),
        # so each is an attempt, as for isinstance() of a class tuple above: made only where the
        # function does not compile without it, and declined by any error it meets, which a
        # program that compiles without it never reaches. Unlike that one's, it is also made where
        # the function infers its return and in module code: what the class may take to code
        # outside the attempt there, such as a return's type, is of a program that does not
        # compile without it. The path's is an attempt of its own, made after the locals', so that
        # an error of its narrowing alone declines it alone
        names = ([n.kids[0].s] if n.kids[0].kind == "name" else []) + [w[1:] for w in n.s.split() if w.startswith("=")]
        hit: list[str] = []
        for nm in names:
            t = out[nm] if nm in out else self.now_type(nm) if nm in self.ltype else ""
            if self.narrowable(nm) and self.is_iface(t):
                hit.append(nm)
        ps = match_subject_fact(self, n.kids[0].s) if n.kids[0].kind == "name" else []
        nt = self.iface_narrow(n.kids[1]) if len(hit) > 0 or len(ps) > 0 else ""
        if nt == "" or (dynamic_program() and self.xtry != "" and not self.xtry.startswith("narrow:")):
            return
        for key in ([hit[0]] if len(hit) > 0 else []) + ([ps[0]] if len(ps) > 0 else []):
            attempt = f"narrow:{self.fnkey(self.curfn)}:{n.line}:{key}:{nt}"
            if self.is_declined(attempt):
                continue
            if not self.is_wanted(attempt):
                self.ncand[attempt] = True
                continue
            if len(ps) > 0 and key == ps[0]:
                out[key] = nt + "\t" + "\t".join(ps[2:])  # (path_fact)
            else:
                for nm in hit:
                    out[nm] = nt
            self.xtry = attempt
    elif k == "matchbind" and truth and n.kids[0].kind == "walrus" and n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s in out and self.narrowable(n.kids[0].s):
        # (case C() as q: the capture, and then q, of a subject that the class test narrowed)
        t = self.ltype[n.kids[0].s]
        if self.is_iface(t) and out[n.kids[0].kids[0].s] in self.classes and not self.is_iface(out[n.kids[0].kids[0].s]):
            out[n.kids[0].s] = out[n.kids[0].kids[0].s]
    elif len(self.preadn) > 0:
        self.narrows_leaf(n, truth, out)  # (a test of an attribute path the statement has read: unions.py)

def gen_callable_narrow(self, t: str, truth: bool) -> str:
    # the type of a value of union type t (or t | None) where callable(x) is truth: its Callable
    # member, or the others, with None where it is not; "" where that decides nothing
    keep = [m for m in umembers(unopt(t)) if is_callable(m) == truth]
    if is_opt(t) and not truth:
        keep.append("None")
    if len(keep) == 0 or len([m for m in umembers(unopt(t)) if is_callable(m)]) == 0:
        return ""
    nt = self.union_type(keep)
    return nt if not nt.startswith("!") and nt != t else ""

def gen_forget_walrus(self, pre: dict[str, str], es: list[Node], guarded: bool = False) -> dict[str, str]:
    # narrowed as it was before expressions es that may not run, or run in a loop, and whose
    # narrowing is not kept (pre), less the names a := in them may have bound since. With
    # guarded, such a name keeps a fact that says only that an object of its class or protocol
    # is not None: each use of that value tests None at run time and raises as CPython does, so
    # the programs that read the name there before es were looked at compile as they did; and a
    # name that each := binds to itself (x := x) keeps its fact, as it keeps its value. So does
    # one that each := binds to a variable of the type the fact gives it (x := v): it holds a
    # value of that type before and after. A variable that es bind more than once does not
    # count: two for clauses may give one name two types, of which ltype has the last
    w: dict[str, bool] = {}
    for e in es:
        if guarded:
            walrus_changes(e, w)
        else:
            walrus_names(e, w)
    if len(w) == 0:
        return pre
    out: dict[str, str] = {}
    for nm in pre:
        if nm.startswith(HELD):
            if nm[len(HELD) :] not in w:
                out[nm] = pre[nm]  # (what a name that was not bound again still holds)
            continue
        t = self.ltype.get(nm, "")
        if nm not in w or (guarded and is_opt(t) and unopt(t) == pre[nm] and (pre[nm] in self.classes or self.is_iface(pre[nm]))):
            out[nm] = pre[nm]
        elif guarded:
            vs: dict[str, bool] = {}
            same = True
            for e in es:
                same = walrus_sources(e, nm, vs) and same
            for v in vs:
                often = 0
                for e in es:
                    often += binds_count(e, v)
                same = same and often <= 1 and self.ltype.get(v, "") == pre[nm]
            if same:
                out[nm] = pre[nm]
    return out

def gen_narrowable(self, name: str) -> bool:
    # a local (or parameter) of an optional type, union, or ordinary class: a global or field
    # may change in a call, and so may a variable that a closure assigns (nonlocal)
    t = self.ltype.get(name, "")
    return (is_opt(t) or is_union(t) or t == "dyn" or (t in self.classes and self.classes[t].tag > 0) or self.is_iface(t)) and not self.is_global(name) and name not in self.nlw

def gen_narrow_by(self, test: Node, truth: bool) -> dict[str, str]:
    # narrowed becomes a copy narrowed by test being truth; the state before is returned
    pre = self.narrowed
    self.narrowed = dict(pre)
    found: dict[str, str] = {}
    self.narrows(test, truth, found)
    for nm in found:
        self.narrowed[nm] = found[nm]
    return pre

def gen_forget(self, body: list[Node], tgt: Node) -> dict[str, str]:
    # a loop: what it binds (in body, and its target tgt) may be None on its later passes, and
    # after it; a copy of the state after it is returned. (An attribute's fact does not outlast
    # the loop's start: its body runs again after what it does: unions.py's path_void.) A def or
    # class statement binds its name too, and so does a := in the target (for d[(x := v)] in ...),
    # but for x := x, which leaves x the value it was (walrus_changes). So does a yield in it, or
    # an await, async for or async with (coroutines.suspends), of a closure's variable that its
    # owner may bind again (cell_void; and path_void, of one that a call may let it bind again)
    self.path_void()
    if len(self.fn.build.cellyield) > 0 and len([st for st in body if has_kind(st, "yield") or suspends(st)]) > 0:
        self.cell_void(self.fn.build.cellyield)
    if len(self.narrowed) > 0:
        names: dict[str, bool] = {}
        collect(body, names)
        deleted(body, names, True)
        tn: list[str] = []
        names_in(tgt, tn)
        for nm in tn:
            names[nm] = True
        walrus_changes(tgt, names)
        self.narrowed = dict(self.narrowed)
        for nm in names:
            if nm in self.narrowed:
                del self.narrowed[nm]
            if HELD + nm in self.narrowed:
                del self.narrowed[HELD + nm]
    return dict(self.narrowed)

# ---- tests the static types decide
# the comparisons of two numbers' order or equality (gen_static)
ORDERS: dict[str, bool] = {"==": True, "!=": True, "<": True, "<=": True, ">": True, ">=": True}


def gen_static(self, n: Node) -> int:
    # 1 or 0 if n is a test whose result the static types decide and that has nothing else to
    # evaluate: isinstance(x, T), x is None and x is not None for a variable x (that is surely
    # assigned), and not/and/or of those; -1 otherwise. A template's function, compiled for
    # its argument types, can so dispatch on them as unannotated code does, also with None is
    # x, x == None and x != None for its parameter x (not where x's class defines __eq__ or
    # __ne__). Elsewhere == runs: the branch it would remove may give a list its item type.
    if n.kind == "matchseq" or n.kind == "matchclass" or n.kind == "matchmap" or n.kind == "matchkey":
        return pattern_static(self, n)
    if self.reflcopies > 1 and refl_fold(n) >= 0:
        return refl_fold(n)  # (a test of the literals an unrolled copy reads: reflection.py)
    k = n.kind
    c = self.const_of(n, {}, True) if self.lit_context() and k != "name" else None
    if c is None and len(self.curfn.lits) > 0:
        c = self.selector_const(n)  # (a test of the literal arguments an instance was compiled for)
    if c is not None:
        # (a test of the constants of a class that specializes on literals)
        held = c.kind == "True" or (c.kind == "tuple" and len(c.kids) > 0) or (c.kind == "str" and c.s != "") or (c.kind == "int" and c.s != "0") or c.kind == "unary"
        return 1 if held else 0
    if k == "cmp" and (n.s == "is" or n.s == "is not") and n.kids[0].kind == "name" and n.kids[1].kind == "name" and n.kids[0].s in self.curfn.sentinels and self.curfn.sentinels[n.kids[0].s] == n.kids[1].s and n.kids[0].s not in self.compvars and n.kids[0].s not in self.nlw and self.globread(n.kids[1].s) and self.static_type(n.kids[0]) != "":
        # p is S of a sentinel parameter (declare_fn): the sentinel itself in the specialization
        # that took it, where p is an object() and no other object() reaches p; a T that holds
        # no object() is not it; but a value of Any's dyn type may be (dynamic Any), and one that
        # a closure assigns (nonlocal p: nlw) may be another object(): run time's
        t = self.static_type(n.kids[0])
        r = 1 if t == OBJECTC else 0 if holds_no_object(t) else -1
        if r >= 0:
            return r if n.s == "is" else 1 - r
    x = nonetest(n)
    if x >= 0 and (x == 1 or n.s == "==" or n.s == "!=") and not (self.curfn.inst and n.kids[x].kind == "name" and n.kids[x].s in self.curfn.params and n.kids[x].s not in self.compvars):
        x = -1
    if k == "name" and self.static_type(n) == "None":
        return 0  # a parameter whose argument is None is false
    if k == "name" and is_tuple(self.static_type(n)):
        return 0 if self.static_type(n) == "tuple[]" else 1  # (*args: the extra arguments)
    if k == "name" and is_kw(self.static_type(n)):
        return 0 if self.static_type(n) == "kw[]" else 1  # (**kwargs: the extra keyword arguments)
    if k == "cmp" and n.s in ORDERS and (self.static_len(n.kids[0]) >= 0 or self.static_len(n.kids[1]) >= 0):
        # len(args) == 2 for a tuple (*args) or a **kwargs record, whose length its type fixes,
        # against an int constant (one that fits in 64 bits: else the test compiles, to its error)
        a = self.static_len(n.kids[0]) if n.kids[0].kind != "int" else int(n.kids[0].s) if int_fits(n.kids[0].s) else -1
        b = self.static_len(n.kids[1]) if n.kids[1].kind != "int" else int(n.kids[1].s) if int_fits(n.kids[1].s) else -1
        if a >= 0 and b >= 0:
            ok = a == b if n.s == "==" else a != b if n.s == "!=" else a < b if n.s == "<" else a <= b if n.s == "<=" else a > b if n.s == ">" else a >= b
            return 1 if ok else 0
    if k == "cmp" and (n.s == "in" or n.s == "not in") and len(n.kids) == 2 and n.kids[0].kind == "str" and n.kids[1].kind == "name" and is_kw(self.static_type(n.kids[1])):
        r = 1 if n.kids[0].s in kw_names(self.static_type(n.kids[1])) else 0  # ("name" in kwargs)
        return r if n.s == "in" else 1 - r
    if k == "unary" and n.s == "not":
        r = self.static(n.kids[0])
        return 1 - r if r >= 0 else -1
    if k == "boolop":
        a = self.static(n.kids[0])
        if a < 0 or (a == 1) == (n.s == "or"):
            return a
        return self.static(n.kids[1])
    if x >= 0:
        t = self.static_type(n.kids[x])
        r = -1 if t == "" or t == "dyn" or (t in self.classes and not self.knownobj(n.kids[x])) or is_opt(t) or (is_union(t) and self.optional(t) == t) else 1 if t == "None" else 0
        if (n.s == "==" or n.s == "!=") and (t == "exc" or (t in self.classes and ("__eq__" in self.classes[t].methods or "__ne__" in self.classes[t].methods))):
            r = -1  # (CPython calls x.__eq__ or __ne__; an exception's class may define one)
        return r if r < 0 or n.s == "is" or n.s == "==" else 1 - r
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s == "hasattr" and not self.bound("hasattr") and len(n.kids) == 3 and n.kids[2].kind == "str":
        t = self.static_type(n.kids[1], True)
        if t == "dyn" or (t in self.classes and self.classes[t].tag > 0):
            return -1  # the concrete class may add attributes beyond the static type
        if t != "" and (self.refl_prop_in(t, n.kids[2].s) or hook_of(self, t) != 0 or self.reference_union(t)):
            return -1  # (a property's getter, a class's __getattr__ or the union's member decides: reflection.py)
        h = self.has(t, n.kids[2].s) if t != "" else -1
        return 1 if h == -1 and self.knownobj(n.kids[1]) else max(h, -1)
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s == "isinstance" and not self.bound("isinstance") and len(n.kids) == 3:
        t = self.static_type(n.kids[1], True)
        r = self.isinst(t, n.kids[2]) if t != "" else -1
        return r if r >= 0 else (1 if r == -2 else 0) if r < -1 and self.knownobj(n.kids[1]) else -1
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s == "__pys_enum_is" and len(n.kids) == 3 and lib_prim(self, n, "enum"):
        # (lib/enum.py's test of an enum class's member, decided by the static types but for an
        # optional or Any value: enum_is_static)
        t = self.static_type(n.kids[1], True)
        ms = self.static_type(n.kids[2], True)
        return self.enum_is_static(t, ms) if t != "" and ms != "" else -1
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s in ["__pys_copy_is_object", "__pys_copy_is_own", "__pys_deepcopy_is_own"] and len(n.kids) == 2 and lib_prim(self, n, "copy"):
        # (lib/copy.py's tests of x's static type, so that copy() and _deepcopy() compile only the
        # copy of x's kind of value: whether x is its own copy, which only None and Any values
        # test at run time (copy_own), and whether it is an object of a class or an Any value
        # left to the copy of an object)
        t = self.static_type(n.kids[1], True)
        if t == "":
            return -1
        if n.kids[0].s != "__pys_copy_is_object":
            return 1 if self.copy_own(t, n.kids[0].s == "__pys_deepcopy_is_own") == 1 else -1
        return 1 if t == "dyn" or unopt(t) in self.classes else 0
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s == "__pys_coro_is" and len(n.kids) == 2 and lib_prim(self, n, "_pystachy_coro"):
        # (lib/_pystachy_coro.py's test of a coroutine, which its static type decides, so that
        # asyncio compiles a coroutine's branch or a future's: coroutines.py's gen_coro_prim)
        return coro_is(self.static_type(n.kids[1], True))
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s == "__pys_is_any" and len(n.kids) == 2 and (lib_prim(self, n, "_pystachy_mappingproxy") or lib_prim(self, n, "_pystachy_bytearray") or lib_prim(self, n, "collections", "collections/__init__.py")):
        # (lib's test of an Any value: builtins.py)
        t = self.static_type(n.kids[1], True)
        return -1 if t == "" else 1 if t == "dyn" else 0
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s == "__pys_same_type" and len(n.kids) == 3 and lib_prim(self, n, "collections", "collections/__init__.py"):
        # (lib's test of two values of the same type, not Any: builtins.py)
        t = self.static_type(n.kids[1], True)
        u = self.static_type(n.kids[2], True)
        return -1 if t == "" or u == "" else 1 if t == u and t != "dyn" else 0
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s == "callable" and not self.bound("callable") and len(n.kids) == 2:
        t = self.static_type(n.kids[1], True)
        r = self.callable_type(t) if t != "" and t != "dyn" else -1
        return r if r >= 0 else 1 if r == -2 and self.knownobj(n.kids[1]) else -1
    return -1

def gen_static_len(self, n: Node) -> int:
    # the length of len(x), for a variable x whose type fixes it (a tuple, **kwargs's record),
    # or -1
    if n.kind != "call" or len(n.kids) != 2 or n.kids[0].kind != "name" or n.kids[0].s != "len" or self.bound("len") or n.kids[1].kind != "name":
        return -1
    t = self.static_type(n.kids[1])
    return len(targs(t)) if is_tuple(t) and t != "tuple[]" else 0 if t == "tuple[]" or t == "kw[]" else len(kw_names(t)) if is_kw(t) else -1

def gen_static_reads(self, n: Node) -> None:
    # test n, which static() decides, still reads the classes of its isinstance() tests where it
    # runs, up to where and/or stops (see isinst_reads)
    if n.kind == "matchseq" or n.kind == "matchclass" or n.kind == "matchmap" or n.kind == "matchkey":
        self.expr(n.kids[0], "")
        if n.kind == "matchclass":
            self.isinst_reads(n.kids[1])
    elif n.kind == "unary" and n.s == "not":
        self.static_reads(n.kids[0])
    elif n.kind == "boolop":
        self.static_reads(n.kids[0])
        if (self.static(n.kids[0]) == 1) != (n.s == "or"):
            self.static_reads(n.kids[1])
    elif n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == "isinstance" and len(n.kids) == 3:
        self.isinst_reads(n.kids[2])

def gen_knownobj(self, n: Node) -> bool:
    # is n a template's parameter whose argument is an object known not to be None (see nnp)
    return n.kind == "name" and n.s in self.curfn.nnp and self.static_type(n) in self.classes


def lib_prim(self, n: Node, mod: str, filename: str = "") -> bool:
    # whether call n is of lib's intrinsic that its callee names, as builtins.py accepts one: in
    # lib's module mod (whose file is mod.py, or the package's filename), with the name unbound and
    # positional arguments (any other call of the name is an ordinary call, of the function the
    # program binds to it or of an undefined name)
    return self.curfn.mod == mod and lib_source(self.curfn.node.line, self.libdir, filename if filename != "" else mod + ".py") and not self.bound(n.kids[0].s) and all([a.kind not in ["kw", "starred", "dstar"] for a in n.kids[1:]])


def nested_owner(self, t: str, a: str) -> str:
    # class t, or the base of it, whose body nests a class named a that no class attribute of
    # it holds (an enum class, or one of a dataclass or a NamedTuple: Loader's nested_classes,
    # which the program reads as C.a), or ""
    c = t
    while c in self.classes:
        if self.classes[c].node.line in NESTED and a in NESTED[self.classes[c].node.line]:
            return c
        c = self.classes[c].base
    return ""


def nested_hint(self, t: str, a: str) -> str:
    # (an error's) how the program reads class a that class t's body nests, if nested_owner finds it
    c = nested_owner(self, t, a)
    return f": {short(c)}.{a}, a class nested in its body, is read as {short(c)}.{a} here (an enum class, or one nested in a dataclass or NamedTuple, is no class attribute)" if c != "" else ""


def gen_has(self, t: str, a: str) -> int:
    # hasattr(x, a) for x of static type t: 1 or 0; for an object's own attribute -1 (true
    # unless it is None), or -2 for a field __init__ may leave unassigned (its flag says).
    # The builtin types have CPython 3.13's attributes.
    if a in HASATTR["any"].split():
        return 1
    if t == "None":
        return 1 if a == "__bool__" else 0
    if is_opt(t):
        r = self.has(unopt(t), a)
        if r != 1 and a == "__bool__":
            self.err(f"hasattr() of '{a}' on a {typestr(t)} is not supported")
        return -1 if r == 1 else 0  # (unless it is None)
    if t in self.classes:
        ci = self.classes[t]
        if t == BYTEARRAYC and self.curfn.mod != BYTEARRAYS and a.startswith("_") and not (a.startswith("__") and a.endswith("__")):
            return 0  # (CPython's bytearray has no such attribute: lib's class's fields and helpers are its own)
        if a == " enum int" and self.enum_intlike(t):
            return 0  # (the compiler's immutable payload is no Python attribute)
        if a == " enum str" and self.enum_builtin(t) == "str":
            return 0
        if "." in a:
            return 0  # (no attribute name: a key of a property's setter, x.setter, or a default_factory's)
        if a in ci.methods and ci.methods[a].prop:
            self.err(f"hasattr() of property '{a}' is not supported: read it in a try/except AttributeError block")
        if a in ["__abstractmethods__", "_abc_impl", "__slots__", "__class_getitem__", "__orig_bases__", "__parameters__"] and self.iterabc_derived(t):
            self.err(f"hasattr() of '{a}' on an object of a class deriving from a class of collections.abc is not supported (ABCMeta gives it attributes of its own)")
        if opaque_class(ci, self.libdir) and self.curfn.mod != ci.mod and a not in ci.methods and (a in ci.ftypes or a in HASATTR["obj"].split() or a in ["__orig_bases__", "__parameters__", "__type_params__"]):
            return 0  # (the module's own fields: CPython's object has none, nor a __dict__ or the attributes of a Python class)
        if self.late_absent(ci, a):
            return 0  # (a field no compiled store assigns yet: Gen.late_fields)
        if a in ci.fflag and t + "." + a not in self.cvars:
            return -2
        if a in ci.methods or a in ci.ftypes:
            return -1
        if nested_owner(self, t, a) != "" or self.nested_class(t, a) != "":
            return -1  # (a class its body nests, which no class attribute holds: Loader's nested_classes, program.nested_templates)
        if t in self.nts:
            self.err(f"hasattr() of '{a}' on a NamedTuple is not supported")
        if (a == "__dict__" or a == "__weakref__") and ci.slotlimit:
            return 0  # (__slots__ without them: CPython's objects have neither)
        if a in HASATTR["obj"].split():
            return -1
        if self.enum_builtin(t) != "" and a in HASATTR[self.enum_builtin(t)].split():
            return -1  # (an IntEnum's, IntFlag's or StrEnum's member is also an int or a str to CPython: their attributes)
        if a == "__annotations__" or (a == "__replace__" and self.is_dc(t)):
            # (a dataclass's __replace__, and the annotations of a class body, its or a base's: a
            # dataclass without fields has none)
            c = t
            while c in self.classes and a == "__annotations__":
                if refl_annotated(refl_body(self.classes[c].node)):
                    return -1
                c = self.classes[c].base
            return -1 if a == "__replace__" else 0
        if a == "__abstractmethods__" or a == "_abc_impl":
            return -1 if self.abc_class(t) else 0  # (ABCMeta's, on each class it makes)
        if a in ["__class_getitem__", "__orig_bases__", "__parameters__", "__type_params__"]:
            # (a generic class's, Generic[T] or class C[T], and its subclasses')
            c = t
            while c in self.classes:
                o = self.classes[c].origin if self.classes[c].origin != "" else c
                if o in self.tparams and (a != "__type_params__" or o in self.pep695):
                    return -1
                c = self.classes[c].base
            return 0
        if self.is_dc(t) and a == "__match_args__":
            # (but for match_args=False, which leaves the one a base dataclass writes, if any)
            c = t
            while c in self.classes and "no-match_args" in self.classes[c].dcopts:
                c = self.classes[c].base
            return -1 if c in self.classes else 0
        return -1 if self.is_dc(t) and a in "__dataclass_fields__ __dataclass_params__".split() else 0
    b = "list" if is_list(t) else "dict" if is_dict(t) else "tuple" if is_tuple(t) or is_vtuple(t) else "int" if t == "bool" else "generator" if is_gen(t) else t
    b = t[: t.find("[")] if is_set(t) else b
    if b == "file" and a in FILE_ATTRS.split() and a not in HASATTR["file"].split():
        self.err(f"hasattr() of '{a}' on a {tname(t)} is not supported: CPython's has it, which Pystachy's file does not")
    if b in HASATTR:
        return 1 if a in HASATTR[b].split() else 0
    self.err(f"hasattr() of '{a}' on a {tname(t)} is not supported")
    return 0

def gen_static_type(self, n: Node, typed: bool = False) -> str:
    # the type of a variable read that cannot fail, or "" (typed: in isinstance or hasattr); and
    # there of an attribute that a test narrowed, whose read is of the value the test read
    # (unions.py's path_value)
    if typed and n.kind == "attr" and len(self.narrowed) > 0 and self.anyopt:
        pk = self.path_key(n)
        return self.path_type(pk, {}, "") if pk != "" and pk in self.narrowed else ""
    if n.kind != "name" or n.chk:
        return ""
    if self.whole != 0 and n.s in self.nonevars:
        # for fills, the parameter at the line of the if: None up to the line that binds it,
        # and then of a type known only once that line is compiled
        if self.whole > 0 and self.whole <= self.nonevars[n.s]:
            return "None"
        self.unsure = self.unsure or n.s not in self.ltype
        return self.ltype.get(n.s, "") if self.whole > 0 else ""
    if self.whole > 0 and typed and self.unbound_local(n.s) and n.s not in self.compvars:
        self.unsure = True  # (a local bound further on, whose type decides isinstance and hasattr)
    if (n.s in self.nonevars or n.s in self.noneglobals) and n.s not in self.ltype:
        return "None"
    if n.s in self.ltype:
        t = self.ltype[n.s]
        if typed and t == NONEVAR:
            # (a local that only None has been assigned so far may hold another value on a
            # loop's later passes, unless None is all that its function assigns it)
            body = self.curfn.node.kids[2].kids if self.curfn.node.kind == "def" else self.curfn.node.kids
            return "None" if only_none(body, n.s) else ""
        nt = self.narrowed[n.s] if n.s in self.narrowed and (is_opt(t) or is_union(t) or t == "dyn" or t in self.classes) and t != NONEVAR else t
        return nt if nt != "dyn[int]" and nt != "dyn[tested]" else "dyn"  # (a box proved to hold an int or a bool, or tested: dynamic.py)
    if self.is_global(n.s) and n.s in self.gtypes and n.s not in self.gflag:
        return self.gtypes[n.s]
    return ""

def gen_isinst(self, t: str, c: Node) -> int:
    # isinstance(x, c) for x of static type t: 1, 0, -2 for "x is not None" and -3 for "x is
    # None" (an optional value, or an object), or -1 when x's value decides otherwise or c is
    # not a type Pystachy knows
    if t == "dyn":
        return 0 if dyn_holds_none(self, c) else -1  # (its box's type decides: dynamic.py)
    if t == BIG:
        t = "int"  # (a promoting int is an int)
    if c.kind == "name" and c.s in self.ifaces and c.s not in self.ltype:
        self.err(f"isinstance() with Protocol {short(c.s)} is not supported (CPython checks a @runtime_checkable protocol's methods by name only when the program runs)")
    if self.is_iface(unopt(t)):
        return 1 if "object" in self.iface_classes(c) else -1  # (its object's class decides: iface_isinst)
    if c.kind == "binop" and c.s == "|":
        # (a union, where None is NoneType; None | None raises, and so does a tuple in it)
        if not self.puretype(c, False):
            return -1
        return self.isinst(t, mk("tuple", "|", c.line, c.kids))
    if is_union(t):
        # (decided where every member decides it alike, and None, where a class's object may be it)
        rs = [self.isinst(m, c) for m in umembers(t)] + ([self.isinst("None", c)] if self.optional(t) == t else [])
        return rs[0] if len([r for r in rs if r != rs[0]]) == 0 and (rs[0] == 1 or rs[0] == 0) else -1
    if is_opt(t):
        # by whether it is None
        r = self.isinst(unopt(t), c)
        n = self.isinst("None", c)
        return r if r == n else -2 if r == 1 and n == 0 else -3 if r == 0 and n == 1 else -1
    if c.kind == "tuple":
        # one of them, tested in order: CPython stops at a match, and raises at an item that is
        # not a type (anywhere in a union, which checks them all when it is built); it has built
        # every item before, also those past the match (see puretype)
        if c.s == "" and not self.puretype(c, False):
            return -1
        r = 0
        for x in c.kids:
            y = self.isnone(t) if x.kind == "None" and c.s == "|" else self.isinst(t, x)
            if y == -1 or (y == 1 and c.s == ""):
                return y
            r = y if r == 0 else r if y == 0 or y == r else 1  # (None or not None: true)
        return r
    if c.kind == "call" and len(c.kids) == 2 and c.kids[0].kind == "name" and c.kids[0].s == "type" and c.kids[1].kind == "None" and not self.bound("type"):
        return self.isnone(t)
    abc = self.cabc_ref(c)
    if abc != "":
        return self.cabc_isinst(t, abc)  # (a class of collections.abc)
    if c.kind != "name" or c.s in self.ltype:
        return -1  # (a local, a parameter among them, decides by its value: one may shadow a class)
    while c.s in self.taliases and self.alias_kept(c.s):
        c = self.alias_value(c.s)  # (Pos = int: the class int, which nothing else binds to Pos)
    if c.s in self.classes:
        if (c.s == "enum$IntEnum" or c.s == "enum$StrEnum" or c.s == "enum$ReprEnum") and t in self.classes and not lib_source(self.curfn.node.line, self.libdir, "enum.py"):
            # (an enum class of int or str and Enum derives from lib/enum.py's _IntMixin or
            # _StrMixin here, which derive from IntEnum and StrEnum: CPython's is no IntEnum)
            fx = [k for k in self.refl_concrete(t) if c.s == "enum$ReprEnum" and self.classes[k].node.line in ENUMCLASSES and "enum$IntFlag" in self.classes and self.derives(k, "enum$IntFlag")]
            if len(fx) > 0:
                what = f"a {short(t)} member" if t == fx[0] else f"a {short(t)} value, which may be a {short(fx[0])} member,"
                self.err(f"isinstance() of {what} and ReprEnum is not supported: an IntFlag class derives from Flag here, where CPython's derives from ReprEnum too")
            mx = [k for k in self.refl_concrete(t) if self.classes[k].node.line in ENUMCLASSES and (self.derives(k, "enum$_IntMixin") or self.derives(k, "enum$_StrMixin"))]
            if len(mx) > 0:
                what = f"a {short(t)} member" if t == mx[0] else f"a {short(t)} value, which may be a {short(mx[0])} member,"
                self.err(f"isinstance() of {what} and {short(c.s)} is not supported: an enum class of {'int' if self.derives(mx[0], 'enum$_IntMixin') else 'str'} and Enum derives from {'IntEnum' if self.derives(mx[0], 'enum$_IntMixin') else 'StrEnum'} here, where CPython's derives from Enum only")
        if c.s == "enum$EnumType" and t in self.classes and enum_type_of(self, t) != t:
            return -2  # (a flag class's _FlagType object, which is CPython's EnumType too: #1974)
        if t in self.classes and self.classes[t].tag > 0:
            if self.derives(t, c.s) or self.tmpl_derives(t, c.s):
                return -2
            if c.s in self.tmpl or len([x for x in self.classes.values() if x.origin == c.s]) > 0:
                # (a class template's: an object of a template hierarchy's class, template_bases, is
                # one where its chain holds a specialization of it)
                if self.tmpl_derives(t, c.s):
                    return -2
                if self.under_tbase(c.s) != "" and self.derives(self.under_tbase(c.s), t):
                    # (a template under an ordinary class that derives from t: each of its
                    # specializations does, which code may make after this test is compiled, and
                    # the next pass makes before it, program.py's late_sub; the value keeps t)
                    return -1
                return -1 if len([x for x in self.classes.values() if x.tag > 0 and self.tmpl_derives(x.name, c.s) and self.derives(x.name, t)]) > 0 else 0
            return -1 if self.derives(c.s, t) or c.s in self.classes[t].overlaps else 0
        # (an exception of class t, or of a builtin one, may be an object of a class deriving from t)
        xc = self.classes[c.s].exc != "" and (t == "exc" or (t in self.classes and (self.derives(t, c.s) or self.derives(c.s, t) or self.exc_overlap(t, c.s))))
        return -2 if t == c.s or (t in self.classes and self.classes[t].origin == c.s) else -1 if xc else 0
    if self.bound(c.s):
        return -1
    if c.s == "object":
        return 1
    kind = "enum$IntEnum" if c.s == "int" else "enum$StrEnum" if c.s == "str" else ""
    if kind in self.classes and t in self.classes and not lib_source(self.curfn.node.line, self.libdir, "enum.py"):
        # (CPython's IntEnum member is an int, a StrEnum member a str: here an object of its class,
        # which a value of a class it derives from, Enum's, may hold too)
        ms = [k for k in self.refl_concrete(t) if self.classes[k].node.line in ENUMCLASSES and (self.derives(k, kind) or (c.s == "int" and "enum$IntFlag" in self.classes and self.derives(k, "enum$IntFlag")))]
        if len(ms) > 0:
            what = f"a {short(t)} member" if t in ms else f"a {short(t)} value, which may be a {short(ms[0])} member,"
            kw = "an IntFlag" if "enum$IntFlag" in self.classes and self.derives(ms[0], "enum$IntFlag") else "an IntEnum" if c.s == "int" else "a StrEnum"
            self.err(f"isinstance() of {what} and {c.s} is not supported: {kw} member is an object of its class (in CPython also {'an int' if c.s == 'int' else 'a str'})")
    if c.s == "int":
        return 1 if t == "int" or t == "bool" else 0
    if c.s == "bool" or c.s == "float" or c.s == "str" or c.s == "bytes":
        return 1 if t == c.s else 0
    if c.s == "tuple" and t in self.nts:
        return -2  # (a tuple, unless it is None)
    if c.s == "tuple" and is_vtuple(t):
        return 1
    if c.s == "dict" and self.dict_object(t):
        return -2  # (unless it is None)
    if self.bkind(t) != "" and self.bkind(t) == c.s:
        return -2  # (an object of a class deriving from it, unless it is None: builtin_bases.py)
    if is_aset(t) and (c.s == "set" or c.s == "frozenset"):
        self.err(f"isinstance() of an AbstractSet value and {c.s} is not supported: the value is a set or a frozenset, which its type does not tell")
    if t == EMPTYFS and (c.s == "set" or c.s == "frozenset"):
        return 1 if c.s == "frozenset" else 0
    if c.s == "list" or c.s == "dict" or c.s == "tuple" or c.s == "set" or c.s == "frozenset":
        return 1 if t.startswith(c.s + "[") else 0
    if c.s == "type" and (t == "exctype" or is_clsval(t)):
        return 1  # (a class object is a type)
    if c.s == "type" and self.enum_view_class(t) != "":
        return 1  # (an enum class as a value, its EnumType object: CPython's EnumType derives from type, #1927)
    if is_excname(c.s) and t != "exc" and not (t in self.classes and self.classes[t].exc != ""):
        return 0  # (a value that is no exception, such as a class object, is no instance of one)
    if c.s == "type" and t.startswith("fn[b:"):
        # a builtin's value: one of CPython's builtin classes (int, list, ...) is a type
        return 1 if t[5:-1] in "bool bytearray bytes classmethod complex dict enumerate filter float frozenset int list map memoryview object property range reversed set slice staticmethod str super tuple type zip".split() else 0
    if c.s == "range" and RANGEC in self.classes:
        return -2 if t == RANGEC else 0  # (an object of lib/_pystachy_range.py's class, unless it is None)
    if c.s == "complex" and COMPLEXC in self.classes:
        return -2 if t == COMPLEXC else 0  # (and of lib/_pystachy_complex.py's: no int or float is one)
    if c.s in "bytearray memoryview complex range slice type".split():
        return 0
    return -1

def gen_cabc_ref(self, c: Node) -> str:
    # the class of collections.abc that isinstance()'s or issubclass()'s second argument c names:
    # collections.abc's name of it, typing's (AbstractSet for Set; typing.Set is set's), or a class
    # of lib's module of them (CABCS, whose own code tests them); "" for another expression
    if c.kind == "name" and c.s.startswith(CABCS + "$"):
        k = c.s[len(CABCS) + 1 :]
        return k if k in ABC_BASES else ""
    if not (c.kind == "attr" or (c.kind == "name" and c.s not in self.classes and self.imported(c.s) != "")):
        return ""
    p = self.imported_ref(c)
    k = p[p.rfind(".") + 1 :]
    if p.startswith("collections.abc.") or p.startswith("_collections_abc."):
        return k if (k in ABC_BASES or k in ABC_METHODS or k in ABC_NOMINAL) and k != "Buffer" else ""
    if p.startswith("typing.") and "." not in p[7:]:
        return ABC_TYPING[k] if k in ABC_TYPING else k if k in ABC_METHODS and k != "Buffer" else ""
    return ""

def gen_cabc_isinst(self, t: str, k: str) -> int:
    # isinstance(x, k) for x of static type t (no union, no optional: isinst splits them), k a
    # class of collections.abc (abc_ref), as isinst's results. CPython's ABCMeta answers by the
    # classes registered with k (its module registers the builtin types), by k's __subclasshook__,
    # which looks for k's methods (ABC_METHODS), and by derivation from k: a builtin type's answer
    # is CPython's, a class's is cabc_exact's for each class an object of t may be of
    if t in self.classes:
        rs = [self.cabc_exact(x, k) for x in self.refl_concrete(t) if x in self.classes]
        if len(rs) > 0 and len([r for r in rs if r != 1]) == 0:
            return -2  # (unless it is None)
        return 0 if len([r for r in rs if r != 0]) == 0 else -1
    if t == "int" or t == "bool" or t == "float" or t == BIG or t == "None" or t == "exc":
        return 1 if k == "Hashable" else 0
    if t == "exctype" or is_clsval(t) or is_fn(t) or is_callable(t):
        return 1 if k == "Hashable" or k == "Callable" else 0  # (a class object, a function, a method)
    if is_gen(t):
        return 1 if k == "Generator" or k == "Iterator" or k == "Iterable" or k == "Hashable" else 0
    if t == "str" or t == "bytes":
        return 1 if k in ["Hashable", "Iterable", "Reversible", "Sized", "Container", "Collection", "Sequence"] or (k == "ByteString" and t == "bytes") else 0
    if is_list(t):
        return 1 if k in ["Iterable", "Reversible", "Sized", "Container", "Collection", "Sequence", "MutableSequence"] else 0
    if is_tuple(t) or is_vtuple(t):
        return 1 if k in ["Hashable", "Iterable", "Reversible", "Sized", "Container", "Collection", "Sequence"] else 0
    if is_dict(t):
        return 1 if k in ["Iterable", "Reversible", "Sized", "Container", "Collection", "Mapping", "MutableMapping"] else 0
    if is_aset(t) and (k == "MutableSet" or k == "Hashable"):
        self.err(f"isinstance() of an AbstractSet value and {k} is not supported: the value is a set or a frozenset, which its type does not tell")
    if is_set(t) or t == EMPTYFS:
        if k == "MutableSet" or k == "Hashable":
            return 1 if (k == "Hashable") == (is_fset(t) or t == EMPTYFS) else 0
        return 1 if k in ["Iterable", "Sized", "Container", "Collection", "Set"] else 0
    return -1

def gen_cabc_issub(self, a: Node, k: str, kn: Node) -> Val:
    # issubclass(a, k), k (node kn) a class of collections.abc: a builtin class answers as its
    # values do (cabc_isinst), a class object as each class it may be does (cabc_exact): by a test
    # of which it is where they answer differently
    v = self.expr(a, "")
    self.isinst_reads(kn)
    b = self.refl_builtin_class(v.t)
    if b != "":
        reps = {"int": "int", "float": "float", "bool": "bool", "str": "str", "bytes": "bytes", "list": "list[int]", "tuple": "tuple[int]",
                "dict": "dict[int,int]", "set": "set[int]", "frozenset": "frozenset[int]", "object": "int", "type": "type[object]"}
        r: int = -1
        if b[7:] in reps:
            r = self.cabc_isinst(reps[b[7:]], k)
        if r < 0:
            self.err(f"issubclass() of {b[7:]} and {k} is not supported")
        return Val("true" if r == 1 else "false", "bool")
    t = unopt(v.t)
    c = clsof(t) if is_clsval(t) else ""
    if c not in self.classes:
        self.err(f"issubclass() of {typestr(v.t)} and {k} is not supported: its first argument is a class of the program here")
    v = self.unwrap(v, "TypeError: issubclass() arg 1 must be a class")
    xs = [x for x in self.refl_concrete(c) if x in self.classes]
    rs = [self.cabc_exact(x, k) for x in xs]
    if len([r for r in rs if r < 0]) > 0:
        self.err(f"issubclass() of {short(c)} and {k} is not supported: a class attribute stands for one of {k}'s methods")
    if len([r for r in rs if r != rs[0]]) == 0:
        return Val("true" if len(rs) > 0 and rs[0] == 1 else "false", "bool")
    res = "false"
    for i in range(len(xs)):
        if rs[i] == 1:
            hit = self.ptr_cmp("==", v, Val(self.refl_record(xs[i]), v.t)).v
            res = hit if res == "false" else self.scalar("or", [Val(res, "bool"), Val(hit, "bool")])
    return Val(res, "bool")

def gen_cabc_exact(self, c: str, k: str) -> int:
    # isinstance(x, k) for x an object of exactly class c (of the program or of lib), k a class of
    # collections.abc: 1 or 0, as CPython's ABCMeta answers for the class c stands for or is (the
    # builtin classes lib's stand for, as CPython registers them; lib's views, which derive from
    # the ABCs in CPython), else by k's methods that c has, or by c's deriving from lib's k
    # (CABCS); -1 where c binds such a name to a class attribute, whose value decides
    o = self.classes[c].origin if self.classes[c].origin != "" else c
    base = self.bkind(c)
    if base == "frozenset" and k == "Hashable":
        # (frozenset's __hash__, but where the class defines __eq__ alone, or __hash__ = None)
        return 0 if self.unhashable(c) or self.classes[c].ftypes.get("__hash__", "") == "None" else 1
    if base != "" and self.cabc_isinst(bopen(base, False), k) == 1:
        return 1  # (the builtin's registered ABCs also recognize its subclass)
    if o == RANGEC:
        return 1 if k in ["Hashable", "Iterable", "Reversible", "Sized", "Container", "Collection", "Sequence"] else 0
    if o == BYTEARRAYC:
        return 1 if k in ["Iterable", "Reversible", "Sized", "Container", "Collection", "Sequence", "MutableSequence", "ByteString"] else 0
    if self.dict_class(o) and not lib_file(self.line, self.libdir):
        # (dicts in CPython; lib's own code tests what they are here, as dict_object's callers do)
        return 1 if k in ["Iterable", "Reversible", "Sized", "Container", "Collection", "Mapping", "MutableMapping"] else 0
    if o.startswith(ITERS + "$"):
        return 1 if k == "Iterator" or k == "Iterable" or k == "Hashable" else 0
    if c in self.nts:
        return 1 if k in ["Hashable", "Iterable", "Reversible", "Sized", "Container", "Collection", "Sequence"] else 0
    if o == "collections$deque" and lib_source(self.classes[o].node.line, self.libdir, "collections/__init__.py") and (k == "Sequence" or k == "MutableSequence"):
        return 1
    if o == "array$array" and lib_source(self.classes[o].node.line, self.libdir, "_pystachy_array.py") and k in ["Reversible", "Sequence", "MutableSequence"]:
        return 1  # (arraymodule.c registers MutableSequence)
    if o == CABCS + "$KeysView" or o == CABCS + "$ItemsView":
        if k == "Set" or k == "MappingView":
            return 1  # (CPython's derive from MappingView and Set)
    if o == CABCS + "$ValuesView" and k == "MappingView":
        return 1
    nominal = CABCS + "$" + k in self.classes and (self.derives(c, CABCS + "$" + k) or self.derives(o, CABCS + "$" + k))
    if k in ABC_NOMINAL or k not in ABC_METHODS:
        return 1 if nominal else 0
    r = self.cabc_methods(c, ABC_METHODS[k])
    return 1 if nominal else r

def gen_cabc_methods(self, c: str, names: list[str]) -> int:
    # CPython's _check_methods(c, *names) for exactly class c: 1 where its class or a base defines
    # each of names as a method, 0 where one is missing, or None (__hash__ = None, which a class
    # that defines __eq__ without __hash__ has, and a dataclass whose __eq__ @dataclass writes);
    # -1 where a class attribute of another value is one of them
    ci = self.classes[c]
    for m in names:
        if m in ci.ftypes and m not in ci.methods:
            if ci.ftypes[m] == "None":
                return 0
            return -1
        if m == "__hash__":
            if self.unhashable(c) or (self.is_dc(c) and "no-eq" not in ci.dcopts and "frozen" not in ci.dcopts and "unsafe_hash" not in ci.dcopts and "__hash__" not in ci.methods):
                return 0
            if self.hash_kind(c) == "":
                return 0
        elif m not in ci.methods:
            base = self.bkind(c)
            if base == "" or m not in HASATTR[base].split():
                return 0
    return 1

def gen_dict_class(self, t: str) -> bool:
    # is t one of lib/collections' mappings, defaultdict, OrderedDict and Counter, or a
    # specialization of one: classes that derive from dict in CPython, and hold a dict here
    if t not in self.classes:
        return False
    o = self.classes[t].origin if self.classes[t].origin != "" else t
    if o != "collections$defaultdict" and o != "collections$OrderedDict" and o != "collections$Counter":
        return False
    return lib_source(self.classes[o].node.line, self.libdir, "collections/__init__.py")

def gen_dict_object(self, t: str) -> bool:
    # does isinstance(x, dict) (and a Mapping) hold for x of static type t, which is no dict: an
    # object of lib/collections' mappings (dict_class), as CPython's derive from dict. Not in
    # lib/'s own code, which tests what they are here, objects that hold a dict (copy's and
    # csv's tests stand for CPython's of exact types, collections' for its own classes)
    return self.dict_class(t) and not lib_file(self.line, self.libdir)

def gen_isnone(self, t: str) -> int:
    # isinstance(x, type(None)) for x of static type t, not an optional one (see isinst)
    return 1 if t == "None" else -3 if t in self.classes else 0

def gen_class_matches(self, c: str, t: Node) -> bool:
    # isinstance's type expression, for an exact ordinary class rather than a static upper bound.
    if t.kind == "tuple" or (t.kind == "binop" and t.s == "|"):
        return any([self.class_matches(c, x) for x in t.kids])
    if self.cabc_ref(t) != "":
        return self.cabc_exact(c, self.cabc_ref(t)) == 1  # (an object of exactly c: not its subclasses')
    if t.kind == "name" and t.s in self.classes:
        return self.derives(c, t.s) or self.tmpl_derives(c, t.s)
    return self.isinst(c, t) in [1, -2]

def gen_obj_isinst(self, v: Val, t: Node) -> Val:
    if not self.puretype(t, False):
        self.err("isinstance() is only supported with the builtin types and classes as its second argument")
    items = isinst_items(t)
    for i in range(len(items)):
        if is_const(items[i]):
            # (an item that is no type, None or another constant: CPython raises TypeError where its
            # test reaches it, past the items before it that v is no instance of, a nested tuple's
            # in order too (#1956))
            before = self.obj_isinst(v, mk("tuple", "", t.line, items[:i])) if i > 0 else Val("false", "bool")
            self.guard(self.scalar("xor", [before, Val("true", "bool")]), "TypeError: isinstance() arg 2 must be a type, a tuple of types, or a union")
            return Val("true", "bool")
    end = self.label()
    nonnull = self.label()
    start = self.cur
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, nonnull)
    self.place(nonnull)
    tag = self.mload('int', v.v)
    r = "false"
    for c in self.classes.values():
        if c.tag > 0 and self.derives(c.name, v.t) and self.class_matches(c.name, t):
            hit = self.num_cmp('==', Val(tag, "int"), Val(str(c.tag), "int")).v
            r = hit if r == "false" else self.scalar('or', [Val(r, 'bool'), Val(hit, 'bool')])
    done = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", "bool", "")
    self.incoming(ph, "true" if self.isinst("None", t) == 1 else "false", start)
    self.incoming(ph, r, done)
    return Val(self.phi(ph), "bool")

def isinst_items(t: Node) -> list[Node]:
    # the types isinstance()'s second argument t names, in the order CPython tests them: a tuple's
    # items, a nested tuple's in their place; t itself otherwise
    if t.kind != "tuple" or t.s != "":
        return [t]
    out: list[Node] = []
    for x in t.kids:
        out.extend(isinst_items(x))
    return out

def gen_isinst_reads(self, c: Node) -> None:
    # c, isinstance's second argument, is built before the test, all of a tuple's or union's
    # items too: a class it names whose class statement may not have run yet raises there,
    # and so does one read through a module whose import raised (modchk)
    if c.kind == "tuple" or (c.kind == "binop" and c.s == "|"):
        for x in c.kids:
            self.isinst_reads(x)
    elif c.kind == "name" and c.s in self.taliases:
        self.expr(c, "")  # (a type alias's variable, Pos = int, unbound before its assignment)
    elif c.kind == "name":
        if c.s in self.deferred_hierarchies:
            self.request_hierarchy(c.s)
        self.class_ahead(c.s)
        self.modchk(c)
        if (c.chk or self.foreign(c.s)) and c.s in self.gflag and c.s in self.classes:
            self.guard(self.scalar('xor', [Val(self.mload('bool', f'@g.{c.s}.def'), 'bool'), Val('true', 'bool')]), self.unbound(c.s))

def gen_puretype(self, c: Node, u: bool) -> bool:
    # can c, isinstance's second argument, be built without running code or raising, as
    # Pystachy compiles none of it: the types Pystachy knows (it decides isinstance(None, c))
    # and None can, in a tuple the other constants too, a builtin's name (an exception class,
    # tested past a match) and typing's names; in a union (u), None | None, a tuple and what
    # is not a type raise
    if c.kind == "binop" and c.s == "|":
        return (c.kids[0].kind != "None" or c.kids[1].kind != "None") and self.puretype(c.kids[0], True) and self.puretype(c.kids[1], True)
    if c.kind == "tuple":
        for x in c.kids:
            if not self.puretype(x, False):
                return False
        return not u
    if not u and c.kind == "name" and c.s in PYBUILTINS and not self.bound(c.s) and self.imported(c.s) == "":
        return True
    return c.kind == "None" or (not u and (is_const(c) or self.typing_ref(c) in TYPING)) or self.isinst("None", c) >= 0

# ---- expressions
def gen_cond(self, n: Node) -> str:
    if n.kind == "name" and "?" in self.rtype(n.s):
        self.allowq = True
        v = self.read(n)
        self.allowq = False
        return self.truth(v)
    if n.kind == "boolop":
        return self.boolop(n, True, "").v
    if n.kind == "unary" and n.s == "not":
        return self.scalar('xor', [Val(self.cond(n.kids[0]), 'bool'), Val('true', 'bool')])
    return self.truth(self.expr(n, ""))

def gen_truth(self, v: Val) -> str:
    if v.t == "dyn":
        return self.dyn_truth(v)  # (dynamic.py)
    if v.t == EMPTYFS:
        return "false"  # (frozenset() that nothing typed: empty)
    if self.bdecays(v.t, BTRUTH):
        v = self.bview(v, True)  # (None, or the builtin container it derives from: builtin_bases.py)
    if is_union(unopt(v.t)):
        return self.uop(v, "truth").v
    t = v.t
    if t == "bool":
        return v.v
    if is_fn(t):
        return "true"  # (a function is true)
    if is_kw(t):
        return "true" if len(kw_names(t)) > 0 else "false"  # (**kwargs: true where a keyword argument was given)
    if t == "int":
        return self.num_cmp("!=", v, Val("0", "int")).v
    if t == BIG:
        return self.big_truth(v)
    if t == "float":
        return self.num_cmp("!=", v, Val("0.0", "float")).v
    if t == "str" or t == "bytes" or is_list(t) or is_dict(t) or is_set(t) or is_vtuple(t):
        return self.num_cmp('!=', Val(self.mload('int', v.v), "int"), Val('0', "int")).v
    if t == "None":
        return "false"
    if is_tuple(t):
        return "false" if t == "tuple[]" else "true"
    if is_opt(t):
        # not None, and then the value's own truth
        nn = self.ptr_cmp('!=', v, Val('null', 'None')).v
        e0 = self.cur
        l1 = self.label()
        l2 = self.label()
        self.cbr(nn, l1, l2)
        self.place(l1)
        r = self.truth(self.deref(v))
        e1 = self.cur
        self.br(l2)
        self.place(l2)
        ph = Ins("phi", "bool", "")
        self.incoming(ph, "false", e0)
        self.incoming(ph, r, e1)
        return self.phi(ph)
    nz = self.ptr_cmp('!=', v, Val('null', 'None')).v
    if t in self.classes and self.classes[t].tag > 0:
        cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, t)]
        if any(["__bool__" in c.methods or "__len__" in c.methods for c in cs]):
            # Truth has its own fallback: a subclass can add __bool__ or __len__ even
            # when the static base has neither. Select the concrete protocol before
            # falling back to object.__bool__, and never inspect a None receiver's tag.
            end = self.label()
            nonnull = self.label()
            start = self.cur
            ph = Ins("phi", "bool", "")
            self.incoming(ph, "false", start)
            self.cbr(nz, nonnull, end)
            self.place(nonnull)
            tag = self.mload('int', v.v)
            narrow = dict(self.narrowed)
            for i in range(len(cs)):
                c = cs[i]
                nxt = self.label() if i + 1 < len(cs) else ""
                if nxt != "":
                    arm = self.label()
                    self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(c.tag), "int")).v, arm, nxt)
                    self.place(arm)
                self.narrowed = dict(narrow)
                r = "true"
                if "__bool__" in c.methods:
                    r = self.coerce(self.call_fn(c.methods["__bool__"], [Val(v.v, c.name)], [], direct=True), "bool").v
                elif "__len__" in c.methods:
                    size = self.call_fn(c.methods["__len__"], [Val(v.v, c.name)], [], direct=True)
                    if size.t == BIG:
                        size = self.big_len(size)
                    else:
                        size = self.coerce(size, "int")
                        self.guard(self.num_cmp('<', Val(size.v, "int"), Val('0', "int")).v, "ValueError: __len__() should return >= 0")
                    r = self.num_cmp('!=', Val(size.v, "int"), Val('0', "int")).v
                if not self.term:
                    self.incoming(ph, r, self.cur)
                    self.br(end)
                if nxt != "":
                    self.place(nxt)
            self.narrowed = narrow
            self.place(end)
            return self.phi(ph)
    if t in self.classes and ("__bool__" in self.classes[t].methods or "__len__" in self.classes[t].methods):
        # None is false; otherwise __bool__, else __len__() != 0
        l1 = self.label()
        l2 = self.label()
        e1 = self.cur
        self.cbr(nz, l1, l2)
        self.place(l1)
        ms = self.classes[t].methods
        if "__bool__" in ms:
            r = self.coerce(self.call_fn(ms["__bool__"], [Val(v.v, t)], []), "bool").v
        else:
            r = self.num_cmp('!=', Val(self.objlen(Val(v.v, t)).v, "int"), Val('0', "int")).v
        e2 = self.cur
        self.br(l2)
        self.place(l2)
        ph = Ins("phi", "bool", "")
        self.incoming(ph, "false", e1)
        self.incoming(ph, r, e2)
        return self.phi(ph)
    return nz

def gen_list_hint_type(self, a: str, b: str) -> str:
    # A supported annotation for mixed scalar rows. This is diagnostic advice only;
    # successful programs keep their existing inference and representation.
    # A promoting int is an int here: the union holds a 64-bit int (bigints.NARROW past 64 bits),
    # as for an iterator's next() in a module that does not opt in (bigints.read_policy)
    a = a.replace(BIG, "int")
    b = b.replace(BIG, "int")
    if is_tuple(a) and is_tuple(b) and len(targs(a)) == len(targs(b)):
        ts = [self.list_hint_type(targs(a)[i], targs(b)[i]) for i in range(len(targs(a)))]
        return self.ctype("tuple", ts) if "" not in ts else ""
    ms = (umembers(unopt(a)) if is_union(unopt(a)) else [unopt(a)]) + (umembers(unopt(b)) if is_union(unopt(b)) else [unopt(b)])
    if any(t not in ["None", "int", "float", "bool", "str"] for t in ms):
        return ""
    t = self.union_type([a, b])
    return "" if t.startswith("!") else t

def gen_scalar_read_value(self, n: Node) -> bool:
    # A bounded, side-effect-free scalar operand tree. Unlike numeric_value's closed
    # function proof, globals are allowed but walrus stores are not: even an arithmetic
    # operand can publish an identity through (saved := G). Never infer types here.
    k = n.kind
    if k in ["int", "float", "True", "False"]:
        return True
    if k == "name":
        return self.qtype(n.s) in ["int", "float", "bool"]
    if k == "attr":
        return self.plain_field(n) in ["int", "float", "bool"]
    if k == "index":
        # Reading a known numeric list or bytes runs no user protocol. Keep the receiver
        # a plain name or plain field: other attributes and calls can run user code first.
        return len(n.kids) == 2 and self.scalar_receiver(n.kids[0]) in ["list[int]", "list[float]", "vtuple[int]", "vtuple[float]", "bytes"] and self.scalar_read_index(n.kids[1])
    if k == "cmp":
        return all(op in ["==", "!=", "<", "<=", ">", ">="] for op in n.s.split(",")) and all(self.scalar_read_value(x) for x in n.kids)
    if k == "call":
        if len(n.kids) != 2 or n.kids[0].kind != "name":
            return False
        callee = n.kids[0].s
        if callee == "len":
            # The length of a builtin sequence, set or dict, a plain name or plain field: its
            # operation is the builtin's, decided by the static type (builtin_bases), and runs
            # no code of the program
            return callee not in self.assigned and callee not in self.aliases and callee not in self.fglobals and callee not in self.gtypes and not self.bound(callee) and self.sized_receiver(n.kids[1])
        return callee in ["int", "float", "bool"] and callee not in self.assigned and callee not in self.aliases and callee not in self.fglobals and callee not in self.gtypes and not self.bound(callee) and self.scalar_read_value(n.kids[1])
    allowed = (k == "binop" and n.s in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]) or (k == "unary" and n.s in ["+", "-", "~", "not"])
    return allowed and all(self.scalar_read_value(x) for x in n.kids)


def gen_sized_receiver(self, n: Node) -> bool:
    # is n a plain name or plain field (scalar_receiver) of a str, bytes, list, dict, set or tuple,
    # whose len() runs no code of the program
    t = self.scalar_receiver(n)
    return t == "str" or t == "bytes" or is_list(t) or is_dict(t) or is_set(t) or is_tuple(t)


def gen_scalar_read_index(self, n: Node) -> bool:
    # An inert index known to remain int/bool, without inference or __index__ calls.
    k = n.kind
    if k in ["int", "True", "False"]:
        return True
    if k == "name":
        return self.qtype(n.s) in ["int", "bool"]
    if k == "attr":
        return self.plain_field(n) in ["int", "bool"]
    if k == "index":
        return len(n.kids) == 2 and self.scalar_receiver(n.kids[0]) in ["list[int]", "vtuple[int]", "bytes"] and self.scalar_read_index(n.kids[1])
    if k == "cmp" or (k == "unary" and n.s == "not"):
        return self.scalar_read_value(n)
    if k == "call":
        return len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s in ["int", "bool"] and self.scalar_read_value(n)
    allowed = (k == "binop" and n.s in ["+", "-", "*", "//", "%", "**", "<<", ">>", "&", "|", "^"]) or (k == "unary" and n.s in ["+", "-", "~"])
    return allowed and all(self.scalar_read_index(x) for x in n.kids)


def gen_plain_field(self, n: Node) -> str:
    # The declared type of o.f, n, where o is a local or parameter of a class whose objects
    # keep f as a plain instance field: reading it runs no code of the program (no property,
    # method, __getattr__ or __getattribute__ in the class, its template or a subclass) and
    # no comparison adapter; else "". Never infers a type.
    if n.kind != "attr" or len(n.kids) != 1 or n.kids[0].kind != "name" or n.kids[0].s not in self.ltype:
        return ""
    return self.class_field(self.ltype[n.kids[0].s], n.s)


def gen_class_field(self, c: str, f: str) -> str:
    # plain_field's type of field f of an object of class c, else ""
    if c not in self.classes or c in self.nts or c in self.curfn.cmptypes:
        return ""
    ci = self.classes[c]
    if ci.exc != "" or f not in ci.ftypes or f not in ci.fpos or f in ci.fextra:
        return ""
    for sub in self.classes.values():
        if self.derives(sub.name, c):
            ms = self.classes[sub.origin].methods if sub.origin != "" and sub.origin in self.classes else sub.methods
            if f in sub.methods or f in ms or "__getattr__" in ms or "__getattribute__" in ms or "__getattr__" in sub.methods or "__getattribute__" in sub.methods:
                return ""
    return ci.ftypes[f]


def gen_scalar_receiver(self, n: Node) -> str:
    # The type of a sequence that a proven scalar read may index: a plain name, or a plain
    # field of one (plain_field), whose read runs no code of the program; else ""
    if n.kind == "name":
        return self.qtype(n.s)
    return self.plain_field(n)


def gen_seq_index(self, n: Node, msg: str, recv: Val | None = None, recvnone: str = "") -> Val:
    # The index n of a builtin sequence (bytes, str, list, Any tuple), which reads it as a
    # number only: a proven scalar index tree (scalar_read_index) publishes no operand's
    # object, as an arithmetic operand does not, so its variable and field reads need no
    # identity snapshot. The sequence's own item read keeps its identity (list_read).
    fn = self.fn
    held = fn.build.scalar_reads
    if not held and self.idhere() and n.kind != "int" and self.scalar_read_index(n):
        fn.build.scalar_reads = True
    try:
        return self.ival(n, msg, True, recv, recvnone, True)
    finally:
        fn.build.scalar_reads = held


def number_rows_attempt(self, items: list[Node]) -> bool:
    # whether a display whose items are rows of numbers (number_rows) holds them as lists of
    # int | float: in the function's attempt, which lasts to its end (gen_function restores
    # xtry) and which any error there declines, so that the next compile of the function types
    # the display by its first row, as before, and reports what that rejects. A function that
    # code in such an attempt calls (and so compiles) joins its rows in that attempt, and so does
    # code in an item join's (variables.py's join_attempt); not code in another kind of attempt,
    # whose error must decline that one alone
    if not number_rows(items) or self.curfn is None:
        return False
    attempt = f"number-rows:{self.fnkey(self.curfn)}"
    if self.is_declined(attempt) or not join_attempt(self.xtry):
        return False
    if self.xtry == "":
        self.xtry = attempt
    return True


def gen_expr(self, n: Node, want: str, returnctx: bool = False, resultsoft: bool = False) -> Val:
    m = dyn_memo_of(self, n) if self.drying > 0 and n.memo > 0 and want == "dyn" and not returnctx and not resultsoft else None
    if m is None or not m.dried:
        return gen_expr_now(self, n, want, returnctx, resultsoft)
    # In a dry run, an item of a display that dyn_mixed has dried (dyn_dry), compiled where an Any
    # value is expected, as a display of Any values compiles its items: the type the first such
    # run gave for the statement, where nothing narrows differently (dyn_dried). Each level of a
    # display nested n deep whose items have no one type dry-runs the levels inside it so, which
    # took time quadratic in n (#781). The run's blocks are dropped, so the value is never read
    narrowing = dyn_narrowing(self)
    if m.anydried and narrowing != "\t" and m.anynarrowing == narrowing:
        self.line = n.line
        return Val("undef", m.anydry)
    v = gen_expr_now(self, n, want, returnctx, resultsoft)
    m = dyn_memo(self, n)  # (after the run, which may compile a statement that starts dmemo anew)
    m.anydry = v.t
    m.anydried = True
    m.anynarrowing = narrowing
    return v


def gen_expr_now(self, n: Node, want: str, returnctx: bool = False, resultsoft: bool = False) -> Val:
    # gen_expr's compilation of n
    self.line = n.line
    want = self.rec_type(want)
    k = n.kind
    if self.drying > 0 and n.memo > 0:
        # In a dry run, an item whose dry-run type this statement has (dyn_dry) is that type
        # again, where nothing narrows differently: a display nested n deep dry-runs each level,
        # and each run compiling the levels inside took time cubic in n (#781). The run's blocks
        # are dropped, so the value is never read
        dried = dyn_dried(self, n, want)
        if dried != "":
            return Val("undef", dried)
    if k == "superbound":
        # Bound arm of a nullable super call, already split from its own-object method.
        return self.super_call(n.kids[0], n.s, n.kids[2:], own_bound=True, captured=self.expr(n.kids[1], ""))
    if k == "superowninit":
        return self.super_own_init(n.kids)
    if k in MATCHKINDS:
        return pattern_expr(self, n)
    if k == "cmfactory":
        # The generated contextmanager factory captures the original receiver and
        # accepts current packed arguments. Its Callable type keeps overrides compatible.
        factory = self.expr(n.kids[0], "")
        parameters = [self.expr(arg, "").t for arg in n.kids[1:]]
        signature = [self.adapter_ret(factory.t, parameters)] + parameters
        # This internal adapter forwards the exact packed values. Public annotation
        # normalization (ctype) would narrow promoting ints inside args/kwds, rejecting
        # keywords or overflowing large arguments before the generator receives them.
        size = 9 + len(signature)
        for t in signature:
            size += len(t)
            if size > TYPE_SIZE:
                self.err(f"type representation exceeds {TYPE_SIZE} bytes; simplify the type or annotate template parameters")
        return self.to_callable(factory, "callable[" + ",".join(signature) + "]")
    if k == "cmref":
        # Preserve contextlib's existing bound-generator metadata. The generated
        # wrapper binds this statically even for None; its private factory runs it.
        receiver = self.expr(n.kids[0], "")
        return Val(receiver.v, f"fn[m:{receiver.t}.{n.s}]")
    resultsoft = resultsoft or n is self.soft
    if returnctx and k in ["binop", "boolop", "ifexp"]:
        # Contextual return inference follows fresh literal trees and calls.
        # Other operations keep the hints their operands already needed.
        want = self.generic_hint(n, want)
    if k == "cmpmissing":
        # A guarded structural adapter proved that this exact operand lacks the
        # field. Evaluate the read's operand before raising; earlier exceptions,
        # untaken branches and cleanup retain their normal control flow.
        o = self.expr(n.kids[0], "")
        self.raise_("AttributeError", self.sconst(f"'{own_name(o.t)}' object has no attribute '{n.kids[1].s}'"))
        return Val("undef", n.s)
    if k == "val":
        return self.vnodes[int(n.s)]  # (a value computed already: see vnode)
    if k == "excinfo":
        # (with_cm's except clause: the exception it handles, and its class's class object)
        if n.s == "type":
            return self.exc_type_of(Val(self.excs[-1].v, "exc"))
        return Val(self.excs[-1].v, "exc")
    if k == "excobj":
        # (exc_ctors: an object of exception class n.s, made of the arguments n.kids)
        return self.exc_of(self.exc_object(n.s, n.kids))
    if k == "int":
        if self.int_policy(n.line) and (not int_fits(n.s) or n.s.lstrip("-")[:2] in ["0x", "0o", "0b"]):
            # (past 64 bits, in a module whose ints promote: the parser keeps a 0x, 0o or 0b
            # literal's digits only there, Parser.exact_ints; bigints.py)
            return self.big_literal(n.s)
        if not int_fits(n.s):
            self.err("integer literal does not fit in 64 bits")
        lit = Val(n.s, "int")
        lit.lit = True
        return lit
    if k == "float":
        lit = Val(fbits(n.s), "float")
        lit.lit = True
        return lit
    if k == "complex" and COMPLEXC in self.classes:
        return self.complex_value(Val(fbits("0.0"), "float"), Val(fbits(n.s[:-1]), "float"))  # (1.5j: complex(0.0, 1.5))
    if k == "str":
        self.modchk(n)
        return Val(self.sconst(n.s), "str")
    if k == "bytes":
        self.modchk(n)
        return Val(self.bconst(n.s), "bytes")
    if k == "True" or k == "False":
        return Val(k.lower(), "bool")
    if k == "None":
        return Val("null", "None")
    if k == "name" and (is_opt(want) or want in self.classes) and want != NONEVAR and self.ltype.get(n.s, "") == NONEVAR:
        # a local only None has been assigned so far, where a T | None is expected
        t0 = self.none_type(n.s)
        self.none_resolve(n.s, t0 if t0 != "" else want)
    if is_opt(want) and k != "ifexp" and k != "boolop":
        want = unopt(want)  # (what types an empty display is the type a value would hold)
    if want == "dyn" and (k == "list" or (k == "listcomp" and n.s != "gen") or k == "dict" or k == "dictcomp" or k == "set" or k == "setcomp"):
        # a display that flows into dynamic storage holds dynamic values from the start, so that
        # every alias of it may store any value into it (dynamic.py)
        want = "list[dyn]" if k == "list" or k == "listcomp" else "set[dyn]" if k == "set" or k == "setcomp" else "dict[dyn,dyn]"
    if is_union(want) and (k == "list" or k == "listcomp" or k == "dict" or k == "dictcomp"):
        # A fresh display can use its one declared container member's element
        # storage. Existing mutable containers are never widened or copied.
        candidates = [m for m in umembers(want) if is_dict(m)] if k == "dict" or k == "dictcomp" else [m for m in umembers(want) if is_list(m)]
        if len(candidates) == 1:
            want = candidates[0]
    if k == "exportbound":
        # A star import uses public names until the module binds __all__. Reuse the
        # global definition flag that ordinary foreign reads check for this variable.
        return self.mem_load(Val("@g." + n.s + ".def", "&bool")) if n.s in self.gflag else Val("true", "bool")
    if k == "name":
        if "?" not in want and same_kind(want, self.ltype.get(n.s, "")) and self.unfilled(n.s):
            self.refine(n.s, want)  # an empty container that nothing fills takes the type expected here
        self.modchk(n)
        return self.read(n, want)
    if k == "badattr":
        self.err(n.s)  # a module attribute that does not exist, or a module used as a value
    if k == "dcfield":
        self.err("a dataclasses.Field object as a value is not supported; its .name is (#486)")
    if k == "lambda":
        return self.closure(n)
    if k == "set":
        return self.set_display(n, want, False, returnctx, resultsoft)
    if k == "setcomp" or k == "dictcomp":
        if n.kids[0].kind != "listcomp" and not (n.kids[0].kind == "asynccomp" and n.kids[0].s != "gen"):
            self.err(UNSUPPORTED[n.kids[0].kind])
        return self.listcomp(n.kids[0], want, "", "", None, k[:-4], resultsoft)
    if k == "asynccomp" and n.s != "gen":
        return self.listcomp(n, want, "", "", None, "list", resultsoft)  # (an asynchronous list comprehension: its async for clauses' loops are async_for's)
    if (k == "asynccomp" or k == "listcomp") and async_genexp(n):
        return self.agen_genexp(n)  # (an asynchronous generator expression, which only async for takes: coroutines.py)
    if k == "dictstar":
        return self.dict_merge(n, want)
    if k == "await":
        return self.await_value(n, want)  # (what the awaitable returns: coroutines.py)
    if k == "yield":
        return self.yield_value(n)  # (what send() sends the generator)
    if k in UNSUPPORTED:
        self.err(UNSUPPORTED[k])
    if k == "walrus":
        v = self.walrus(n, want)
        self.gencall = ""  # (its target holds a generator the call made: no loop owns it, owned_gen)
        return v
    if k == "binop" and n.s == "%" and self.refl_dict_of(n.kids[1]) is not None and (n.kids[0].kind == "str" or (n.kids[0].kind == "name" and self.const_str(n.kids[0]).kind == "str")):
        return self.refl_percent(n.kids[0].s if n.kids[0].kind == "str" else self.strglobals[n.kids[0].s], n.kids[1])  # (fmt % vars(x): reflection.py)
    if k == "binop" and n.s == "%" and n.kids[0].kind == "str":
        return self.percent(n.kids[0].s, n.kids[1], True)
    if k == "binop" and n.s == "%" and n.kids[0].kind == "name" and self.const_str(n.kids[0]).kind == "str":
        return self.percent(self.strglobals[n.kids[0].s], n.kids[1], False)  # (FMT % args of a module's FMT = "...")
    if k == "binop" and n.s == "|" and n.kids[0].kind == "dict" and len(n.kids[0].kids) == 0 and not is_dict(unopt(want)):
        # {} | d: the empty display takes d's type (it has nothing to evaluate first)
        b = self.expr(n.kids[1], "", resultsoft=resultsoft)
        return fresh_arith(self, n.s, want, resultsoft, self.expr(n.kids[0], unopt(b.t) if is_dict(unopt(b.t)) else ""), b)
    if k == "binop":
        scalar_fn = self.fn
        scalar_held = scalar_fn.build.scalar_reads
        quiet_held = scalar_fn.build.idquiet
        # (x % m may be x itself, as CPython's remainder is: mod_identity. Its left operand is no
        # operand that only arithmetic reads, unless it is a new number itself)
        left_kept = kept_remainder(n) and keeps_operand(n.kids[0])
        if not scalar_held and self.idhere() and self.scalar_read_value(n):
            scalar_fn.build.scalar_reads = True
        elif self.idhere() and n.s in ARITH_OPS and len(n.kids) == 2:
            # a call beside a proven scalar: only this arithmetic reads its number (idquiet)
            for j in range(2):
                if n.kids[j].kind == "call" and self.scalar_read_value(n.kids[1 - j]) and not (left_kept and j == 0):
                    scalar_fn.build.idquiet = n.kids[j]
        tree = scalar_fn.build.scalar_reads
        try:
            if n.s == "&" and (wraps(n.kids[0]) or wraps(n.kids[1])) and not self.int_policy(n.line):
                return self.masked(n, want, resultsoft)
            scalar_fn.build.scalar_reads = scalar_held if left_kept else tree
            if not operand_held(self, n.s, want):
                a = self.expr(n.kids[0], want if want != "" else set_beside_any(self, n.kids[0], n.kids[1]), resultsoft=resultsoft)
                scalar_fn.build.scalar_reads = tree
                # ({None} | {x}: a set of None alone does not type the display beside it)
                bw = "" if is_set(a.t) and selem(a.t) == "None" and n.kids[1].kind == "set" else a.t
                return fresh_arith(self, n.s, want, resultsoft, a, self.expr(n.kids[1], bw, resultsoft=resultsoft))
            ka: list[str] = []
            a = left_operand(self, n.kids[0], want, resultsoft, ka)  # (an operand is not the result)
            scalar_fn.build.scalar_reads = tree
            if len(ka) == 0:
                return fresh_arith(self, n.s, want, resultsoft, a, self.expr(n.kids[1], a.t, resultsoft=resultsoft))
            kb: list[str] = []
            b = left_operand(self, n.kids[1], ka[0], resultsoft, kb)
            ab = operand_pair(self, n.s, a, ka[0], b, kb[0] if len(kb) > 0 else "")
            return fresh_arith(self, n.s, want, resultsoft, ab[0], ab[1])
        finally:
            scalar_fn.build.scalar_reads = scalar_held
            scalar_fn.build.idquiet = quiet_held
    if k == "unary":
        return self.unary(n)
    if k == "boolop":
        return self.boolop(n, False, want, resultsoft)
    if k == "cmp":
        scalar_fn = self.fn
        scalar_held = scalar_fn.build.scalar_reads
        if not scalar_held and self.idhere() and self.scalar_read_value(n):
            scalar_fn.build.scalar_reads = True
        try:
            return self.compare(n)
        finally:
            scalar_fn.build.scalar_reads = scalar_held
    if k == "ifexp":
        return self.ifexp(n, want, resultsoft)
    if k == "call":
        return self.agen_call(n, self.call(n, want, resultsoft))  # (an async generator's object only async for takes: coroutines.py)
    if k == "enummember":
        return self.enum_member(n, want)  # (an enum member, its class attribute's default: Loader's enum_classes)
    if k == "enumalias":
        return self.enum_alias(n, want)  # (an enum member's alias: the member whose value it has)
    if k == "attr":
        pk = self.path_key(n) if self.anyopt else ""
        if pk != "" and pk in self.narrowed:
            pv = self.path_value(n, pk)  # (an attribute that a test narrowed: the value it read, unions.py)
            if pv.t != "":
                return pv
        path = self.dotted(n)
        if path != "" and path[: path.rfind(".")] not in MODATTRS:
            self.modchk(n)
            return self.modattr(path)
        tc = n.kids[0]
        if is_super(tc) and not self.bound("super"):
            return self.super_call(tc, n.s, [], read=True)
        if n.s == "__dict__" and self.refl_dict_of(n) is not None:
            self.err(VARS_USES)
        if tc.kind == "dcfield":
            if n.s != "name":
                self.err(f"the attribute {n.s} of a dataclasses.Field is not supported; its name is (#486)")
            return Val(self.sconst(tc.s), "str")
        if (n.s == "__name__" or n.s == "__qualname__" or n.s == "__module__") and self.refl_typeof(tc) is not None:
            # type(x).__name__ and x.__class__.__name__: its class's name (an exception's, its
            # ExcClass's), see refl_type_attr
            x = self.refl_typeof(tc)
            if x is not None:
                return self.refl_type_attr(x, n.s)
        c = n.kids[0].s if n.kids[0].kind == "name" and n.kids[0].s not in self.ltype else ""
        if c in self.classes and n.s == "__class__" and self.dyn_policy(n.line):
            return self.refl_type_value(self.expr(n.kids[0], ""))
        if c in self.xmods and n.s == "__module__":
            # (an exception class's that the program assigns: its ExcClass's, as it shows it then)
            self.class_ready(n.kids[0])
            self.xcls[c] = True
            cls = self.rt("pys_exc_proto", "ptr", [f"ptr {self.sconst(c)}", f"ptr @x.{c}"])
            return Val(self.rt("pys_exc_module", "ptr", [f"ptr {cls}"]), "str")
        if c in self.classes and n.s == "__members__" and self.classes[c].node.line in ENUMCLASSES:
            self.class_ready(n.kids[0])
            return self.expr(mk("call", "", n.line, [mk("attr", "_members_view_", n.line, [self.enum_view(c, n.line)])]), "")  # (its EnumType object's)
        # (C.__qualname__ and C.__module__: where a module opts in to dynamic Any, and those of a
        # class whose class object is a value, class_values.py, or of a class template, whose names
        # are its own whatever its specializations, as type(x).__name__ gives them)
        metadata = c in self.classes and self.classes[c].exc == "" and n.s in ["__qualname__", "__module__"] and (self.dyn_policy(n.line) or self.class_value_problem(c) == "" or (c in self.tmpl and self.classes[c].bad == ""))
        inherited_meta = metadata and n.s in self.classes[c].fdefault and self.default_home(self.classes[c], n.s) is not self.classes[c]
        if c in self.classes and ((c in self.nts and (n.s == "_fields" or n.s == "_field_defaults")) or (c not in self.nts and n.s in self.classes[c].fdefault and not inherited_meta)):
            return self.class_attr(n.kids[0], n.s)
        if c in self.classes and n.s == "__name__":
            self.class_ready(n.kids[0])
            return Val(self.sconst(own_name(c)), "str")  # (C.__name__, and cls.__name__ in a class method: a nested class's last part)
        if metadata:
            self.class_ready(n.kids[0])
            return Val(self.sconst(self.refl_type_name(c, n.s)), "str")
        if c in self.classes and self.classes[c].exc != "" and (n.s == "__qualname__" or n.s == "__module__"):
            # (an exception class's, as its class object's: runtime.c's pys_exc_name, pys_exc_module)
            self.class_ready(n.kids[0])
            q = self.exc_disp(c)  # (its module's name, then its __qualname__, short(c))
            return Val(self.sconst(short(c) if n.s == "__qualname__" else q[: len(q) - len(short(c)) - 1] if len(q) > len(short(c)) else "__main__"), "str")
        if c in self.classes:
            self.no_class_attr(c, n.s)
        o = self.expr(n.kids[0], "")
        if n.s == "args" and self.exc_args_read(o):
            return self.exc_args_of(o, n)  # (e.args of an exception: exceptions.py)
        if self.reference_union(o.t) or (self.rolex != o.v and self.role_field(o.t, n.s)):
            # Share getattr's exact-class arms, including property calls and
            # missing-field errors, without boxing any native field storage. An attribute
            # that a secondary base declares is read so too (role_field).
            return self.refl_getattr([self.vnode(o), mk("str", n.s, n.line, [])], want, True)
        if o.t in self.curfn.cmptypes and o.t in self.classes:
            ci = self.classes[o.t]
            canonical = self.classes[self.curfn.cmptypes[o.t]]
            if n.s not in ci.ftypes and n.s not in ci.methods and "__getattr__" not in ci.methods and "__getattribute__" not in ci.methods:
                # A concrete comparison helper keeps the same guarded object.
                # Carry only its missing-read type through separately keyed
                # helper instances; no missing storage is fabricated.
                missingtype = canonical.ftypes.get(n.s, "")
                if missingtype == "":
                    missingtype = comparison_property_type(self, canonical, n.s)
                if missingtype != "":
                    self.notnone(o, f"AttributeError: 'NoneType' object has no attribute '{n.s}'")
                    self.raise_("AttributeError", self.sconst(f"'{own_name(o.t)}' object has no attribute '{n.s}'"))
                    return Val("undef", missingtype)
        if o.t == "dyn":
            return self.dyn_getattr(o, n.s)  # (its box's class's attribute: dynamic.py)
        if n.s == "__class__" and self.dyn_policy(n.line):
            if o.t == "exc" or o.t == "opt[exc]" or (o.t in self.classes and self.classes[o.t].exc != ""):
                return self.exc_type_of(o)
            if o.t not in self.classes or (n.s not in self.classes[o.t].ftypes and n.s not in self.classes[o.t].methods):
                if any(c in self.classes and (n.s in self.classes[c].ftypes or n.s in self.classes[c].methods) for c in self.refl_concrete(o.t)):
                    # A subclass may shadow object.__class__ even though this
                    # static base does not. The existing boxed-class dispatcher
                    # preserves that exact lookup and the receiver's identity.
                    return self.dyn_getattr(self.dyn_box(o), n.s)
                if self.class_value_typed(o, self.knownobj(n.kids[0])):
                    return self.class_value_of(o, self.knownobj(n.kids[0]))  # (as in other modules)
                return self.refl_type_value(o)
        builtin_class = self.refl_builtin_class(o.t)
        if builtin_class != "" and n.s in ["__name__", "__qualname__", "__module__"]:
            return Val(self.sconst(self.refl_type_name(builtin_class, n.s)), "str")
        if is_fn(o.t) and (n.s == "__name__" or n.s == "__qualname__"):
            # (a function of a module's top level, or a builtin: its own name; a closure's
            # qualified name is outer.<locals>.name, a bound method's C.name)
            fk = o.t[5:-1]
            if o.t.startswith("fn[u:"):
                return Val(self.sconst(fk[fk.find(".") + 1 :] if n.s == "__name__" else fk), "str")
            if o.t.startswith("fn[m:"):
                mn = fk[fk.rfind(".") + 1 :]
                cn = fk[: fk.rfind(".")]
                ci = self.classes[cn]
                f = ci.methods[mn]
                name = f.node.pyname if f.node.pyname != "" else mn
                qn = self.sconst(name if n.s == "__name__" else self.qualname(f))
                if ci.tag > 0:
                    # Contextmanager metadata can bind a class-call receiver that is None.
                    # It has no class tag: retain the canonical method's static name there,
                    # and preserve the existing virtual metadata lookup for actual objects.
                    end = self.label()
                    nonnull = self.label()
                    start = self.cur
                    staticname = qn
                    self.cbr(self.ptr_cmp('==', o, Val('null', 'None')).v, end, nonnull)
                    self.place(nonnull)
                    tag = self.mload('int', o.v)
                    for cc in self.classes.values():
                        if cc.tag > 0 and cc.name != cn and self.derives(cc.name, cn):
                            matches = self.num_cmp('==', Val(tag, "int"), Val(str(cc.tag), "int")).v
                            f = cc.methods[mn]
                            name = f.node.pyname if f.node.pyname != "" else mn
                            subname = self.sconst(name if n.s == "__name__" else self.qualname(f))
                            qn = self.select(matches, Val(subname, 'str'), Val(qn, 'str'))
                    done = self.cur
                    self.br(end)
                    self.place(end)
                    ph = Ins("phi", "str", "")
                    self.incoming(ph, staticname, start)
                    self.incoming(ph, qn, done)
                    qn = self.phi(ph)
                return Val(qn, "str")
            if o.t.startswith("fn[d:"):
                mn = fk[: fk.find(":")]
                return Val(self.sconst(mn if n.s == "__name__" else tname(fk[fk.find(":") + 1 :]) + "." + mn), "str")
            if o.t.startswith("fn[c:"):
                clo = self.closures[int(fk[: fk.find(":")])]
                if clo.wunknown != "":
                    self.err(clo.wunknown)
                if clo.wname != "":
                    return Val(self.sconst(clo.wname if n.s == "__name__" else clo.wqual), "str")  # (functools.wraps())
                return Val(self.sconst(clo.name if n.s == "__name__" else clo.qual), "str")
            return Val(self.sconst(short(fk) if o.t.startswith("fn[f:") else fk[fk.rfind(".") + 1 :]), "str")
        if o.t in self.nts and (n.s == "_fields" or n.s == "_field_defaults"):
            self.notnone(o, f"AttributeError: 'NoneType' object has no attribute '{n.s}'")
            if n.s == "_field_defaults":
                return self.nt_defaults(self.classes[o.t].origin if self.classes[o.t].origin != "" else o.t)
            return self.tuple_([Val(self.sconst(x), "str") for x in self.classes[o.t].fields])
        sv = self.stop_read(n) if o.t == "exc" and n.s == "value" else Val("", "")
        if sv.t != "":
            return sv  # (StopIteration.value of a coroutine's send(None): coroutines.stop_pattern)
        if unopt(o.t) == "exc" and n.s == "value":
            return self.exc_stop_value(o, n)  # (elsewhere, of its args: exceptions.py)
        if is_coro(unopt(o.t)):
            self.err(f"'coroutine' object attribute '{n.s}' is not supported")
        if o.t == "exc" and n.s == "__cause__" and self.causeread:
            # (raise ... from c's c, or the StopIteration of PEP 479's RuntimeError; else None)
            return Val(self.rt("pys_exc_cause", "ptr", [f"ptr {o.v}"]), "opt[exc]")
        if unopt(o.t) == "exctype" and (n.s == "__name__" or n.s == "__qualname__" or n.s == "__module__"):
            # (an exception class's class object: its name, qualified name and module)
            o = self.unwrap(o, f"AttributeError: 'NoneType' object has no attribute '{n.s}'")
            fn = "pys_exc_module" if n.s == "__module__" else "pys_exc_qualname" if n.s == "__qualname__" else "pys_exc_name"
            return Val(self.rt(fn, "ptr", [f"ptr {o.v}"]), "str")
        if is_clsval(unopt(o.t)) and (n.s == "__name__" or n.s == "__qualname__" or n.s == "__module__"):
            return self.class_value_name(o, n.s)  # (an ordinary class's class object: class_values.py)
        if is_clsval(unopt(o.t)) and clsof(unopt(o.t)) in self.classes and clsof(unopt(o.t)) not in self.nts and n.s in self.classes[clsof(unopt(o.t))].fdefault and n.s not in self.classes[clsof(unopt(o.t))].methods:
            return self.class_value_attr(o, n.s)  # (a class attribute, through the class object)
        if is_clsval(unopt(o.t)) and clsof(unopt(o.t)) == "object" and len(self.class_value_having(n.s, False)) > 0:
            return self.class_value_attr(o, n.s)  # (through any class's class object: of the classes that bind it)
        if n.s == "__class__" and self.class_value_named(o.t) and not self.dyn_policy(self.line) and "__class__" not in self.classes[o.t].ftypes and "__class__" not in self.classes[o.t].methods:
            return self.class_value_of(o, self.knownobj(n.kids[0]))  # (an object's class: its class object)
        if o.t == "file" and (n.s == "closed" or n.s == "name" or n.s == "mode"):
            r = self.rt(f"pys_file_{n.s}", "i64" if n.s == "closed" else "ptr", [f"ptr {o.v}"])
            return self.num_cmp('!=', Val(r, "int"), Val('0', "int")) if n.s == "closed" else Val(r, "str")
        ev = self.enum_view_class(o.t)
        if ev != "" and n.s in ["__name__", "__qualname__", "__module__"]:
            # (an enum class as a value, its EnumType object: the class's own names, as C.<name>
            # reads them, once the object has been evaluated)
            return Val(self.sconst(own_name(ev) if n.s == "__name__" else self.refl_type_name(ev, n.s)), "str")
        if ev != "" and n.s not in self.classes[o.t].ftypes and n.s not in self.classes[o.t].methods and n.s in self.classes[ev].fdefault:
            # (an enum class as a value, its EnumType object, held by a variable, a field or a class
            # attribute: a member, an alias or another class attribute of the class its type names,
            # read as C.name reads it once the object has been evaluated)
            return self.class_attr(mk("name", ev, n.line, []), n.s)
        if has_hook(self, o.t) and hook_missing(self, o.t, n.s):
            return hook_read(self, o, n.s)  # (its class's __getattr__: reflection.py)
        bm = self.method_value(o, n.s, n is self.stmtexpr)
        if bm.t != "":
            return bm
        if o.t in self.classes:
            self.fn_attr_read(o, n.s)
        self.glue_field(o, n.s)
        self.fieldcmp = n is self.cmpnode  # (o.f is None: see none_field)
        if hook_reads(self, o.t, n.s):
            pk = ""  # (a read that may call __getattr__: a call, as a property's is, and no path)
        plive = pk != "" and pk in self.narrowed and self.path_type(pk, {}, "") != ""
        pcall = self.pcall
        pmark = self.path_mark()
        fv = self.getfield(o, self.field(o, n.s), n.s)
        self.fieldcmp = False
        if pk != "":
            # (a field's load stores no attribute: what it writes is its own, the box of a number
            # that has an identity for Any values, dynamic.py)
            self.path_undo(pmark, [], [])
            self.pcall = pcall
        if pk != "" and fv.v.startswith("%") and (is_opt(fv.t) or is_union(fv.t) or fv.t in self.classes):
            if plive:
                return self.path_again(n, pk, fv)  # (a test narrowed it, and the value it read is not at hand here: unions.py)
            self.path_read(n, fv, self.pseq, self.cur)  # (a field's load, which a test of it may narrow: unions.py)
        return fv
    if k == "index":
        return self.index(n, want)
    if k == "slice":
        o = self.bdecay(self.expr(n.kids[0], ""), BITEM)  # (a list subclass's slice is a list's: builtin_bases.py)
        if o.t == RANGEC:
            # a range object's slice: the range of those items (lib/_pystachy_range.py's _slice,
            # of the bounds given, a bool as an int, else None)
            bs: list[Node] = [self.vnode(o)]
            for bx in n.kids[1:] + [mk("omit", "", n.line, [])] * (4 - len(n.kids)):
                bv = self.expr(bx, "int") if bx.kind != "omit" else Val("null", "None")
                bs.append(self.vnode(self.as_int(bv) if bv.t == "bool" else bv))
            return self.call_fn(self.funcs[RANGES + "$_slice"], [], bs)
        if unopt(o.t) == BYTEARRAYC:
            # a bytearray's slice: lib/_pystachy_bytearray.py's _getslice, of the bounds as written,
            # once they are evaluated, of an object that is not None (a class's value may be)
            bounds = self.slice_written(n.kids[1:])
            o = self.unwrap(o, "TypeError: 'NoneType' object is not subscriptable")
            self.notnone(o, "TypeError: 'NoneType' object is not subscriptable")
            return self.protocol(o, "_getslice", bounds)
        if o.t == "dyn":
            return self.dyn_slice(o, n.kids[1:])  # (by its box's type, of the bounds as Any values: dynamic.py)
        fold = is_tuple(unopt(o.t)) or o.t in self.nts  # (constant bounds: the items' types)
        dvs: list[Val] = []
        bnd = [self.slice_bound(n.kids[1], dvs, fold), self.slice_bound(n.kids[2], dvs, fold)]
        step = self.slice_step(n.kids[3], dvs, fold) if len(n.kids) == 4 else "1"
        o = self.unwrap(o, "TypeError: 'NoneType' object is not subscriptable")
        if o.t in self.classes and o.t not in self.nts and "__getitem__" not in self.classes[o.t].methods:
            self.err(f"'{tname(o.t)}' object is not subscriptable")
        if o.t in self.classes and o.t not in self.nts:
            self.err(f"slicing an object is not supported: {short(o.t)}.__getitem__ would take a slice object, which Pystachy does not have")
        ss = [bnd[0], bnd[1], step]
        self.slice_dyn(ss, dvs)
        bnd = ss[:2]
        step = ss[2]
        if is_tuple(o.t) or o.t in self.nts:
            return self.slice_tuple(o, bnd, step)
        if is_vtuple(o.t):
            return Val(self.rt("pys_vtuple_slice", "ptr", [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}", f"i64 {step}"]), o.t)
        if o.t != "str" and o.t != "bytes" and not is_list(o.t):
            self.err(f"'{o.t}' cannot be sliced")
        if step == "1":
            fn = "pys_str_slice" if o.t == "str" else "pys_bytes_slice" if o.t == "bytes" else "pys_list_slice"
            sliced = Val(self.rt(fn, "ptr", [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}"]), o.t)
        else:
            fn = "pys_str_slice_step" if o.t == "str" else "pys_bytes_slice_step" if o.t == "bytes" else "pys_list_slice_step"
            sliced = Val(self.rt(fn, "ptr", [f"ptr {o.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}", f"i64 {step}"]), o.t)
        # (a list's slice is a new list: where it flows into Any storage, of its items' boxes)
        return self.dyn_fresh_items(sliced) if want == "dyn" and not resultsoft and is_list(o.t) else sliced
    if (k == "list" or k == "tuple") and len([x for x in n.kids if x.kind == "starred"]) > 0:
        return self.star_display(n, want)  # ([a, *xs], (a, *xs))
    if k == "list":
        if self.bkind(unopt(want)) == "list" and "?" not in self.bbase(unopt(want)):
            want = self.bbase(unopt(want))  # (a display is a list, typed as the list that the class expected there derives from: builtin_bases.py)
        et = elem(want) if is_list(want) and "?" not in want else ""
        soft = n is self.soft  # (an operand of ==: as its items are, see compare)
        if et == "" and not soft and self.dyn_policy(n.line) and not typed_choice(want, "list") and self.dyn_mixed(n.kids, n.kids):
            et = "dyn"  # (items of no one type: dynamic values, and the displays among them hold them too)
        items: list[Val] = []
        kept: dict[int, Val] = {}  # (tuples of promoting ints, which the list holds as they are: held)
        given = et != ""
        if not given and not soft and not self.dyn_policy(n.line) and not int_lists() and number_rows_attempt(self, n.kids):
            # (rows of ints and of floats: lists of their union, as if annotated so, where the
            # first row's type would reject a later one; not in a program whose lists of ints hold
            # promoting ints, which the union holds in 64 bits: docs/python-int.md)
            et = self.ctype("list", [self.union_type(["int", "float"])])
            given = True
        jt = ""
        for e in n.kids:
            v = self.expr(e, et, returnctx, resultsoft)
            if (et == "dyn" or self.list_id_kind(self.ctype("list", [et if et != "" else v.t])) != 0) and v.idslot != "":
                # A later item may rebind this local before the display stores its
                # items. Capture its object now, while repeated reads share its slot.
                v.idfrom = self.dyn_id_box(v).v
            if is_tuple(v.t) and BIG in v.t and int_lists():
                kept[len(items)] = v
                v = Val(v.v, narrow_type(v.t))  # (typed as the list's item for what follows: bigints.held)
            elif is_tuple(v.t) and BIG in v.t:
                v = self.big_tuple_narrow(v)  # (an item holds 64-bit ints, and is typed so: bigints.py)
            if et == "" and v.t != "None":
                et = v.t
            # (the items' types together; distinct iterators: their Iterator[T], interfaces.py, made
            # only where the display has no expected item type, which would make its join unused,
            # and in a module that does not compile Any dynamically, whose items stay Any values)
            jt = v.t if jt == "" else self.join(jt, v.t) or (self.iter_join(jt, v.t) if not given and not self.dyn_policy(n.line) else "") or "-"
            items.append(v)
        if (returnctx or resultsoft) and given and len([v for v in items if not self.widens(v.t, et) and not self.boxes(v.t, et) and not (is_fn(v.t) and is_callable(unopt(et)))]) > 0:
            # A comparison's expected type is only a hint. Keep the display's
            # own inference if an item cannot enter that representation.
            given = False
            et = ""
            for v in items:
                if et == "" and v.t != "None":
                    et = v.t
        if not given and (is_opt(jt) or is_tuple(jt) or is_clsval(jt) or self.is_iface(jt)):
            et = jt  # None among strings (or T | None among T): T | None (also as tuple items); class objects: of a base class in common; distinct iterators: their Iterator[T]
        if not given and self.class_join(et, jt, "") != "":
            et = jt  # (objects of classes of one hierarchy: of their nearest common base)
        if not given and jt == "-" and self.dyn_policy(n.line) and not typed_choice(want, "list") and not self.dyn_callables([v.t for v in items]):
            et = "dyn"  # (items of no one type, in a module that compiles Any so: dynamic values)
        if given and soft:
            for v in items:
                et = self.wider(et, v.t) or et
        if et == "" or et == "None":
            self.err(f"cannot infer the type of {'an empty list' if len(items) == 0 else 'a list of None'}; add a type annotation (xs: list[T] = [], or -> list[T] on a function returning the list)")
        for v in items if not is_list(want) and et in self.classes else items[:0]:
            e0 = et
            while et in self.classes and self.classes[et].exc != "" and v.t in self.classes and not self.derives(v.t, et):
                et = self.classes[et].base  # (exception objects of several classes: a base of them all)
            if e0 in self.classes and et not in self.classes:
                self.err(f"objects of the exception classes {short(e0)} and {short(v.t)} in one list are not supported: no class of the program is a base of both (give them one: class Base(Exception), class {short(e0)}(Base), ...)")
        if not given and jt == "-":
            hint = items[0].t
            for v in items[1:]:
                hint = self.list_hint_type(hint, v.t) if hint != "" else ""
            if hint != "" and not self.term and len([v for v in items if not self.widens(v.t, et) and not self.converts(v.t, et)]) > 0:
                et = hint  # (items of mixed scalar types: of their union, as if annotated)
            for v in items if hint != "" and et != hint else items[:0]:
                if not (self.term and v.v == "undef") and not self.widens(v.t, et) and not self.converts(v.t, et):
                    self.line = n.line
                    advice = typestr(hint).replace("float | int", "int | float")
                    numeric = "; for numeric promotion instead, write float literals or use float() on the integer items" if all(x.t in ["int", "float"] for x in items) else ""
                    self.err(f"expected {typestr(et)}, got {typestr(v.t)}; this list literal needs list[{advice}] to preserve its mixed item types (include enclosing containers in the annotation){numeric}")
        lty = self.ctype("list", [et])
        if lty == "list[dyn]":
            et = "dyn"  # (where the items are Any values or containers: ctype)
        elif is_union(elem(lty)) and not is_union(et):
            et = elem(lty)  # (a list/dict subclass's family, which ctype gives its base's items)
        # (functions aside: each is a type of its own, which the error they get says)
        mixed = not given and jt == "-" and et != "dyn" and not self.dyn_policy(n.line) and len([v for v in items if is_fn(v.t) or is_callable(unopt(v.t))]) == 0
        depth = len(self.making)
        if mixed:
            self.making.append(MIXED.replace("{}", "list display's items"))  # (an item that et does not hold: say what would)
        try:
            items = [self.list_hold(kept[i] if i in kept else items[i], et) for i in range(len(items))]
        finally:
            # (to the depth before: an error that unwinds here may have emptied the list, gen_err)
            while len(self.making) > depth:
                self.making.pop()
        if len(items) >= 32:
            constant = self.list_const(n, items, lty)
            if constant.v != "":
                return constant
        r = self.rt("pys_list_new_atomic" if atomic_list(lty) else "pys_list_new", "ptr", [f"i64 {len(items)}"], t=lty)
        for v in items:
            self.list_store(Val(r, lty), v, "append")
        return Val(r, lty)
    if k == "dict":
        if self.bkind(unopt(want)) == "dict" and "?" not in self.bbase(unopt(want)):
            want = self.bbase(unopt(want))  # (a display is a dict, typed as the dict that the class expected there derives from: builtin_bases.py)
        kv = targs(want) if is_dict(want) and "?" not in want else ["", ""]
        soft = n is self.soft
        if kv[1] == "" and not soft and self.dyn_policy(n.line) and not typed_choice(want, "dict") and (self.dyn_mixed([n.kids[i] for i in range(0, len(n.kids), 2)], n.kids) or self.dyn_mixed([n.kids[i] for i in range(1, len(n.kids), 2)], n.kids)):
            kv = ["dyn", "dyn"]  # (keys or values of no one type: dynamic.py)
        ks: list[Val] = []
        vs: list[Val] = []
        kkept: dict[int, Val] = {}  # (keys and values that are tuples of promoting ints, which the dict holds as they are: held)
        vkept: dict[int, Val] = {}
        given = kv[1] != ""
        kgiven = kv[0] != ""
        if not given and not soft and not self.dyn_policy(n.line) and not int_lists() and number_rows_attempt(self, [n.kids[i] for i in range(1, len(n.kids), 2)]):
            kv[1] = self.ctype("list", [self.union_type(["int", "float"])])  # (values that are rows of ints and of floats: as a list display's rows)
            given = True
        jt = ""
        kj = ""
        for i in range(0, len(n.kids), 2):
            a = self.expr(n.kids[i], kv[0], returnctx, resultsoft)
            if kv[0] == "dyn" and a.idslot != "":
                a.idfrom = self.dyn_id_box(a).v
            if is_tuple(a.t) and BIG in a.t and int_lists():
                kkept[len(ks)] = a
                a = Val(a.v, narrow_type(a.t))  # (typed as the dict's key for what follows: bigints.held)
            elif is_tuple(a.t) and BIG in a.t:
                a = self.big_tuple_narrow(a)  # (keys and values hold 64-bit ints, and are typed so: bigints.py)
            if kv[0] == "":
                kv[0] = a.t
            b = self.expr(n.kids[i + 1], kv[1], returnctx, resultsoft)
            if kv[1] == "dyn" and b.idslot != "":
                b.idfrom = self.dyn_id_box(b).v
            if is_tuple(b.t) and BIG in b.t and int_lists():
                vkept[len(vs)] = b
                b = Val(b.v, narrow_type(b.t))  # (typed as the dict's value for what follows: bigints.held)
            elif is_tuple(b.t) and BIG in b.t:
                b = self.big_tuple_narrow(b)
            if kv[1] == "" and b.t != "None":
                kv[1] = b.t
            jt = b.t if jt == "" else self.join(jt, b.t) or (self.iter_join(jt, b.t) if not given and not self.dyn_policy(n.line) else "") or "-"  # (as a list's)
            kj = a.t if kj == "" else self.join(kj, a.t) or "-"
            ks.append(a)
            vs.append(b)
        if (returnctx or resultsoft) and kgiven and len([v for v in ks if not self.widens(v.t, kv[0]) and not self.boxes(v.t, kv[0])]) > 0:
            kgiven = False
            kv[0] = ks[0].t
        if (returnctx or resultsoft) and given and len([v for v in vs if not self.widens(v.t, kv[1]) and not self.boxes(v.t, kv[1]) and not (is_fn(v.t) and is_callable(unopt(kv[1])))]) > 0:
            given = False
            kv[1] = ""
            for v in vs:
                if kv[1] == "" and v.t != "None":
                    kv[1] = v.t
        if not given and (is_opt(jt) or is_tuple(jt) or is_vtuple(jt) or is_clsval(jt) or self.is_iface(jt)):
            kv[1] = jt  # None among strings (or T | None among T): T | None (also as tuple items; tuples of other lengths: tuple[T, ...]); class objects: of a base class in common; distinct iterators: their Iterator[T]
        if not given and self.class_join(kv[1], jt, "") != "":
            kv[1] = jt  # (objects of classes of one hierarchy: of their nearest common base)
        if not kgiven and is_clsval(kj):
            kv[0] = kj  # (class objects as keys: of a base class their classes have in common)
        if not kgiven and self.refl_builtin_class(kj) != "":
            kv[0] = "type[object]"  # (a builtin class named as the key: its class object)
        if not given and jt == "-" and not self.term:
            vh = vs[0].t
            for b in vs[1:]:
                vh = self.list_hint_type(vh, b.t) if vh != "" else ""
            if vh != "":
                kv[1] = vh  # (values of mixed scalar types: of their union, as if annotated)
        if not kgiven and is_tuple(kj):
            kv[0] = self.none_items(kj)
        if self.dyn_policy(n.line) and not typed_choice(want, "dict") and ((not given and jt == "-" and not self.dyn_callables([b.t for b in vs])) or (not kgiven and kj == "-")):
            kv = ["dyn", "dyn"]  # (keys or values of no one type, in a module that compiles Any so: dynamic.py)
        if given and soft:
            for b in vs:
                kv[1] = self.wider(kv[1], b.t) or kv[1]
        if kv[0] == "" or kv[1] == "":
            self.err(f"cannot infer the type of {'an empty dict' if len(ks) == 0 else 'a dict of None values'}; add a type annotation (d: dict[K, V] = {{}}, or -> dict[K, V] on a function returning the dict)")
        if self.ctype("dict", kv) == "dict[dyn,dyn]":
            kv = ["dyn", "dyn"]  # (where the values are Any values or containers: ctype)
        elif is_union(targs(self.ctype("dict", kv))[1]) and not is_union(kv[1]):
            kv[1] = targs(self.ctype("dict", kv))[1]  # (a list/dict subclass's family: as a list's)
        if kv[0] == BIG:
            kv[0] = "int"  # (a dict of int keys, which holds promoting ints where the program's dicts do: dict_put)
        ks = [self.key_coerce(kkept[i] if i in kkept else ks[i], kv[0]) for i in range(len(ks))]
        if kv[1] == BIG:
            kv[1] = "int"  # (a dict of ints, which holds promoting ints where the program's dicts do: dict_store)
        mixed = not given and jt == "-" and kv[1] != "dyn" and not self.dyn_policy(n.line) and len([b for b in vs if is_fn(b.t) or is_callable(unopt(b.t))]) == 0
        depth = len(self.making)
        if mixed:
            self.making.append(MIXED.replace("{}", "dict display's values"))  # (a value that kv[1] does not hold: say what would)
        try:
            vs = [self.list_hold(vkept[i] if i in vkept else vs[i], kv[1]) for i in range(len(vs))]
        finally:
            while len(self.making) > depth:
                self.making.pop()  # (as a list display's)
        if self.key_problem(kv[0]) != "":
            self.err(self.key_problem(kv[0]))
        r = self.rt("pys_dict_new_atomic" if atomic_dict(self.ctype("dict", kv)) else "pys_dict_new", "ptr", [f"i64 {self.key_kind(kv[0], True)}", f"i64 {len(ks)}"], t=self.ctype("dict", kv))
        for i in range(len(ks)):
            self.dict_put(Val(r, self.ctype("dict", kv)), ks[i], self.key_slot(ks[i]), vs[i], kv)
        return Val(r, self.ctype("dict", kv))
    if k == "tuple":
        tms = [m for m in umembers(unopt(want)) if is_tuple(m) or is_vtuple(m)] if is_union(unopt(want)) else []
        if len(tms) == 1:
            want = tms[0]  # (where a union is expected: a display of its one tuple type, whose items type an empty list's)
        ws = targs(want) if is_tuple(want) else ["dyn"] * len(n.kids) if want == "dyn" else []  # (dynamic items: dynamic.py)
        if is_vtuple(unopt(want)) and targs(unopt(want))[0] == "dyn":
            # Box each fresh item while its numeric identity is still available;
            # first storing it in a typed tuple loses that companion (#858).
            ws = ["dyn"] * len(n.kids)
        vals: list[Val] = []
        for i in range(len(n.kids)):
            v = self.expr(n.kids[i], ws[i] if i < len(ws) else "", returnctx, resultsoft)
            if i < len(ws) and v.t != ws[i] and self.widens(v.t, ws[i]):
                v = Val(v.v, ws[i])  # (None as an object, T as T | None)
            elif i < len(ws) and self.converts(v.t, ws[i]) and (not is_sopt(v.t) or ws[i] == "dyn") and not (int_lists() and big_viewable(v.t, ws[i])):
                # An Any item must capture optional numeric identity before a
                # typed tuple slot would discard the original box's provenance.
                v = self.coerce(v, ws[i])  # (an int as an int | None: its box; a tuple of promoting ints stays one, as its int items do: bigints.held)
            elif i < len(ws) and is_fn(v.t) and is_callable(unopt(ws[i])):
                v = self.coerce(v, ws[i])  # (a function where a Callable is expected: made one)
            if is_vtuple(unopt(want)) and self.list_id_kind(self.ctype("list", [targs(unopt(want))[0]])) != 0 and v.idslot != "":
                v.idfrom = self.dyn_id_box(v).v
            vals.append(v)
        tconst = self.tuple_const(n, vals)
        if tconst.v != "":
            return tconst  # (a display of literals: CPython's constant, the same object at each run)
        if is_vtuple(want) and not resultsoft:
            # Every item is evaluated before these remaining coercions. want is also
            # an operand hint: concatenation may widen it (int plus int | None).
            # Comparisons preserve each side's own element representation.
            et = targs(want)[0]
            if all(self.widens(v.t, et) or self.boxes(v.t, et) or (v.t == BIG and et in ["int", "opt[int]"]) or (v.t == BIGOPT and et == "opt[int]") for v in vals):
                return self.vtuple_make([self.coerce(v, et) for v in vals], want)
        return self.stack_tuple(vals) if n is self.stkkey else self.tuple_(vals)
    if k == "listcomp":
        if n.s == "gen":
            return self.genexp_value(n)  # (where no consumer takes its items at once: a generator)
        unrolled = self.unroll(n)
        if unrolled is not None:
            return self.expr(mk("list", "", n.line, unrolled), want, resultsoft=resultsoft)
        return self.listcomp(n, want, resultsoft=resultsoft)
    if k == "fstr":
        parts: list[Val] = []
        for part in n.kids:
            if part.kind == "fmt" and self.refl_textual(part.kids[0]) and part.kids[1].kind == "str" and part.kids[1].s == "":
                parts.append(self.refl_finish(self.refl_defer(part.kids[0]), "str"))  # (f"{vars(o)}": reflection.py)
            elif part.kind == "fmt":
                parts.append(self.format_(self.expr(part.kids[0], ""), part.kids[1]))
            elif part.kind == "str":
                parts.append(Val(self.sconst(part.s), "str"))
            else:
                parts.append(self.to_str(self.expr(part, "")))  # compiler-written parts (dataclass __repr__)
        return self.concat(parts)
    self.err(f"unsupported expression '{k}'")
    return Val("", "")

def gen_class_shadow(self, ci: ClassInfo, a: str) -> str:
    # A class under a template may acquire an inherited attribute through cls. Its
    # specializations share one shadow slot, which is absent until the first store.
    c = ci.origin if ci.origin in self.classes and a in self.classes[ci.origin].fdefault and self.classes[ci.origin].fdefault[a] is ci.fdefault.get(a, None) else ci.name
    h = self.classes[c]
    if c + "." + a not in self.cstores or h.base not in self.classes or a not in h.fdefault or self.classes[h.base].fdefault.get(a, None) is not h.fdefault[a]:
        return ""
    b = h.base
    while b in self.classes:
        if self.tmpl_of(b) != "":
            return f"@d.s.{c}.{a}"
        b = self.classes[b].base
    return ""


def gen_class_slot(self, ci: ClassInfo, a: str, box: bool = False, binding: bool = False) -> Val:
    # Resolve the inherited default at runtime: before a shadow's first store a
    # later base-class assignment remains visible, afterwards only that shadow is.
    self.class_default(ci, a)
    if box and not numeric_identity(self.default_home(ci, a).ftypes[a]):
        # A factory's instance field may hold a number while its shared class
        # default remains a string or bool. That default has no numeric companion.
        # Give this read an empty local slot, never a fictitious class global.
        absent = self.alloca("dyn", "")
        self.mem_store(Val(absent, "&dyn"), Val("null", "dyn"))
        return Val(absent, "&dyn")
    suffix = ".box" if box else ".bound" if binding else ""
    c = ci.origin if ci.origin in self.classes and a in self.classes[ci.origin].fdefault and self.classes[ci.origin].fdefault[a] is ci.fdefault[a] else ci.name
    h = self.classes[c]
    t = "dyn" if box else RTPTR if binding else self.default_home(ci, a).ftypes[a] if "<factory>(" in ci.speckey else ci.ftypes[a]
    slot = Val(ci.fglob[a] + suffix, "&" + t)
    if h.base in self.classes and a in self.classes[h.base].fdefault and self.classes[h.base].fdefault[a] is h.fdefault[a]:
        slot = self.class_slot(self.classes[h.base], a, box, binding)
    shadow = self.class_shadow(h, a)
    if shadow != "":
        if shadow not in self.cshadowed:
            self.cshadowed[shadow] = True
            self.global_var(shadow, h.ftypes[a])
            self.global_var(shadow + ".set", "bool")
            if is_callable(unopt(h.ftypes[a])):
                self.global_var(shadow + ".bound", RTPTR)
            if numeric_identity(h.ftypes[a]) and self.class_identity(h):
                self.global_var(shadow + ".box", "dyn")
        chosen = self.select(self.mload("bool", shadow + ".set"), Val(shadow + suffix, "%ptr"), Val(slot.v, "%ptr"))
        return self.cast(Val(chosen, "%ptr"), "&" + t, "bits")
    return slot


def gen_class_attr(self, cn: Node, a: str) -> Val:
    # C.a through the class: a NamedTuple's _fields, or the value a class-body default binds
    # (instances read it until they assign the field; C.a = v is not supported)
    ci = self.class_ready(cn)
    if ci.name in self.nts and a == "_fields":
        return self.tuple_([Val(self.sconst(x), "str") for x in self.nt_fields(ci.name)])
    if ci.name in self.nts and a == "_field_defaults":
        return self.nt_defaults(ci.name)
    t = ci.ftypes[a]
    identity = numeric_identity(t) and self.class_identity(ci)
    if is_const(ci.fdefault[a]) and cn.s + "." + a not in self.cvars and not identity and self.class_shadow(ci, a) == "":
        return field_value(self, ci, a, self.expr(ci.fdefault[a], t))
    self.class_default(ci, a)
    v = self.mem_load(self.class_slot(ci, a))
    if identity and self.idhere():
        self.dyn_id_read(v, self.class_slot(ci, a, True).v)
    return v

def gen_class_stores(self, ns: list[Node], cls: str, c: str) -> None:
    # the attributes the program assigns through a class's name (C.x = v, C.x += v), as
    # cvar_stores finds them, before the classes' fields are declared (Gen.cstores): what a
    # class template's specialization that a declaration's annotation makes goes by (specialize).
    # In the body of a class method of class c, its parameter cls names c, which declare_fn has
    # not written in its place yet
    for n in ns:
        if n.kind == "assign" or ((n.kind == "augassign" or n.kind == "annassign") and len(n.kids) > 0):  # (no list made at other nodes)
            ts: list[Node] = n.kids[:-1] if n.kind == "assign" else [n.kids[0]]
            while len(ts) > 0:
                t = ts.pop()
                if t.kind == "tuple" or t.kind == "starred":
                    ts.extend(t.kids)
                elif t.kind == "attr" and t.kids[0].kind == "name" and cls != "" and t.kids[0].s == cls:
                    self.cstores[c + "." + t.s] = True
                elif t.kind == "attr" and t.kids[0].kind == "name" and t.kids[0].s in self.classes:
                    self.cstores[t.kids[0].s + "." + t.s] = True
        self.class_stores(n.kids, cls, c)

def gen_cvar_stores(self, ns: list[Node]) -> None:
    # the class attributes the program assigns through their class (C.x = v, C.x += v; a class
    # method's cls.x is C.x): those of a plain class become class variables (self.cvars), read
    # from their global by C.x and by the objects that have not assigned x themselves
    for n in ns:
        if n.kind == "assign" or ((n.kind == "augassign" or n.kind == "annassign") and len(n.kids) > 0):  # (no list made at other nodes)
            ts: list[Node] = n.kids[:-1] if n.kind == "assign" else [n.kids[0]]
            while len(ts) > 0:
                t = ts.pop()
                if t.kind == "tuple" or t.kind == "starred":
                    ts.extend(t.kids)
                elif t.kind == "attr" and t.kids[0].kind == "name" and t.kids[0].s in self.classes:
                    c = t.kids[0].s
                    if t.s == "__module__" and self.classes[c].exc != "" and self.classes[c].ftypes.get("__module__", "str") == "str":
                        # (its ExcClass's displayed name changes: exc_set_module; a __module__ its class
                        # body declares of another type, __module__: int = 1, stays a class variable)
                        self.xmods[c] = True
                    if not self.is_dc(c) and t.s in self.classes[c].fdefault:
                        self.cvars[c + "." + t.s] = True
                        # (and of the exception classes that share it, see cvar)
                        h = self.default_home(self.classes[c], t.s)
                        for x in self.classes.values():
                            related = self.classes[c].tag > 0 and x.tag > 0 and (self.derives(c, x.name) or self.derives(x.name, c))
                            if t.s in x.ftypes and (related or (t.s in x.fdefault and self.cvar_home(x, t.s) is h)):
                                self.cvars[x.name + "." + t.s] = True
                                if t.s in x.fdefault:
                                    # (and of the class whose class statement makes the global that x's
                                    # objects read: a class template under c, or a class that derives
                                    # from one, that binds the attribute again. It derives from no class
                                    # itself, template_under, so it is not related, but its
                                    # specializations are)
                                    self.cvars[self.cvar_home(x, t.s).name + "." + t.s] = True
        self.cvar_stores(n.kids)

def gen_cvar_home(self, x: ClassInfo, a: str) -> ClassInfo:
    # the class whose class body binds class attribute a of x (default_home), a class template
    # for its specializations, which share its class variables (specialize)
    h = self.default_home(x, a)
    while h.origin in self.classes and a in self.classes[h.origin].fdefault and self.classes[h.origin].fdefault[a] is h.fdefault[a]:
        h = self.default_home(self.classes[h.origin], a)
    return h

def gen_cvar(self, cn: Node, a: str) -> ClassInfo:
    # the class that C.a = ... assigns a class variable of (see cvar_stores), checked
    c = cn.s
    if self.is_dc(c):
        self.err(f"assigning to a class attribute of {'NamedTuple' if c in self.nts else 'dataclass'} {short(c)} ({short(c)}.{a} = ...) is not supported")
    if c in self.classes and self.classes[c].node.line in ENUMCLASSES and a in self.classes[c].fdefault and self.classes[c].fdefault[a].kind in ["enummember", "enumalias"]:
        self.err(f"cannot reassign member '{a}'")  # (CPython's AttributeError)
    if c + "." + a not in self.cvars:
        self.err(f"type object '{short(c)}' has no attribute '{a}': adding a class attribute by assigning it is not supported (declare it in the class body, {a}: T = ...)")
    # an exception class shares the class variables it inherits with its base (default_home):
    # one global each, which the objects of both read
    ci = self.classes[c]
    h = self.default_home(ci, a)
    if h is not ci and self.class_shadow(ci, a) == "":
        how = f" (cls in class method {self.curfn.name}(), which {short(c)} inherits)" if self.curfn.deco == "classmethod" and self.curfn.cls == c and self.curfn.name not in self.body_names(ci.node) else ""
        self.err(f"assigning class attribute '{a}' through {short(c)}{how}, which inherits it from {short(h.name)}, is not supported (CPython would give {short(c)} an attribute of its own; {short(h.name)}.{a} = ... changes the one they share)")
    for x in self.classes.values():
        if ci.tag == 0 and a in x.fdefault and x is not ci and (self.derives(x.name, c) or self.derives(c, x.name)) and self.default_home(x, a) is not h:
            self.err(f"assigning class attribute {short(c)}.{a} is not supported where {short(x.name)} binds '{a}' in its class body too: an object's class attribute is read through the class of its static type (no dispatch on the object's class)")
    return self.class_ready(cn)

def gen_class_store(self, ci: ClassInfo, a: str, v: Val, initial: bool = False) -> None:
    # C.a = v through the class: its class variable's global
    self.class_default(ci, a)
    shadow = self.class_shadow(ci, a)
    slot = ci.fglob[a]
    if shadow != "":
        self.class_slot(ci, a)  # declares the slot and its absent/present flag
        slot = shadow
    self.mstore(ci.ftypes[a], field_value(self, ci, a, v).v, slot)
    if is_callable(unopt(ci.ftypes[a])) and ci.name + "." + a in self.cvars:
        # Only the initializer can use the class body's source information.
        # A subsequent store of an unknown callback clears the binding code.
        # (An optional Callable's function binds as the Callable's; None has no code.)
        ft, prefix = self.callback_source(ci, a) if initial else (v.t, "")
        code = self.bound_callback_code(ci.name, unopt(ci.ftypes[a]), ft, prefix)
        if code == "null":
            code = self.unbound_callback_code(ci.name, unopt(ci.ftypes[a]), ft)  # (one that raises where binding does not compile)
        self.mstore(RTPTR, code, slot + ".bound")
    if numeric_identity(ci.ftypes[a]) and self.class_identity(ci):
        self.dyn_id_store(slot + ".box", v, ci.ftypes[a])
    if shadow != "":
        self.mstore("bool", "true", shadow + ".set")

def gen_no_class_attr(self, c: str, a: str) -> None:
    # C.a where class C binds no class attribute a: CPython's AttributeError, or why it is not supported
    ci = self.classes[c]
    if ci.bad != "":
        self.err(ci.bad)
    if c in self.nts and a in self.nt_fields(c):
        self.err(f"reading a NamedTuple's field through its class ({short(c)}.{a}, a descriptor in CPython) is not supported")
    if c in self.nts and a == "__doc__":
        self.err(f"reading the __doc__ of NamedTuple {short(c)} is not supported (Pystachy keeps no docstrings of classes)")
    if a in ci.methods:
        if ci.methods[a].prop:
            self.err(f"{short(c)}.{a} is a property: read it on an instance")
        self.err(f"method '{short(c)}.{a}' cannot be used as a value (call it)")
    if a in ci.fields:
        self.err(f"type object '{short(c)}' has no attribute '{a}' (its objects have the field '{a}')")
    self.err(f"type object '{short(c)}' has no attribute '{a}'" + nested_hint(self, c, a))

def gen_class_ready(self, cn: Node) -> ClassInfo:
    # the class that name cn reads (C.a, C.m(...)), checked where its class statement may not
    # have run yet, or where the import that binds it (or its module) may have raised
    c = cn.s
    self.class_ahead(c)  # (not where cn is a local of the function, assigned further on)
    ci = self.classes[c]
    if ci.bad != "":
        self.err(ci.bad)
    self.modchk(cn)
    if (cn.chk or self.foreign(c)) and c in self.gflag and not cn.made:
        # (not C of the reads of C.x that typing_forms makes of a class body's names, which
        # read the namespace of the class statement that runs: class_consts)
        self.guard(self.scalar('xor', [Val(self.mload('bool', f'@g.{c}.def'), 'bool'), Val('true', 'bool')]), self.unbound(c))
    return ci

def gen_class_call(self, cn: Node, m: str, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    # C.m(...): a static or class method called through its class (cls.m(...) in a class method)
    ci = self.class_ready(cn)
    if self.nested_class(cn.s, m) != "":
        # (C.Inner(...) of a nested class template, which no class attribute holds: its objects,
        # made as Inner(...) makes them, program.nested_templates)
        return self.class_new(self.nested_class(cn.s, m), args, want, resultsoft)
    if m not in ci.methods and m in ci.fdefault and cn.s not in self.nts:
        return self.obj_call(self.class_attr(cn, m), args, want, resultsoft)  # (C.k(args) of a class attribute k)
    if m not in ci.methods and m == "register" and self.abc_class(cn.s):
        self.err(f"{short(cn.s)}.register() is not supported: isinstance() and issubclass() of an ABC are decided by the class statements, so no class can become a virtual subclass")
    if m not in ci.methods:
        self.err(f"type object '{short(cn.s)}' has no attribute '{m}'")
    f = ci.methods[m]
    if self.is_iface(cn.s):
        # (CPython runs the Protocol's own method body there, `...` giving None, not the method
        # of the object passed; the body is not kept: interfaces.py's protocol_class)
        self.err(f"{short(cn.s)}.{m}(...) through Protocol {short(cn.s)} itself is not supported: CPython runs the protocol's own method body there, not the object's method (call it on the value, o.{m}(...))")
    if f.prop:
        self.err(f"{short(cn.s)}.{m} is a property: read it on an instance")
    if f.bad == STUB.replace("NAME", m):
        self.err(f.bad)  # (an imported module's: CPython's stub raises NotImplementedError, however it is called)
    if f.deco == "":
        # C.m(o, ...) of a method of its objects: C's own, called on o, an object of C or of a
        # class that derives from it, as CPython calls the function. Outside ordinary
        # inheritance, C.__init__(o, ...) stays unsupported (class_call_init.py, mpz_unbound_init.py)
        if ci.tag > 0 or m != "__init__":
            if len(args) == 0 or args[0].kind in ["kw", "starred", "dstar"]:
                self.err(f"{short(cn.s)}.{m}() needs an instance as its first argument")
            o = self.expr(args[0], cn.s)
            own = cn.s
            if cn.s in self.tmpl and o.t in self.classes and not self.derives(o.t, cn.s):
                # (an object of a specialization of class template C, or of a class that derives
                # from one: that specialization's method, which is C's for its types)
                own = o.t
                while own in self.classes and self.tmpl_of(own) != cn.s:
                    own = self.classes[own].base
                if own in self.classes and m in self.classes[own].methods:
                    f = self.classes[own].methods[m]
            if o.t not in self.classes or own not in self.classes or not self.derives(o.t, own):
                self.err(f"{short(cn.s)}.{m}() needs an instance of {short(cn.s)}")
            # This reads C.m, not o.m: evaluate all arguments and let the body use self,
            # which may be None. Its separate specialization retains dereference guards.
            return self.call_fn(f, [o], args[1:], want, direct=True, resultsoft=resultsoft, unbound=True)
        self.err(f"{short(cn.s)}.{m}() is a method of its objects: calling it through the class is not supported; call it on an object, o.{m}(...)")
    self.cls_bound(f, cn.s, False)
    return self.call_fn(f, [], args, want, resultsoft=resultsoft)

def gen_template_class_call(self, o: Val, m: str) -> bool:
    if o.t not in self.classes or self.classes[o.t].tag == 0 or self.classes[o.t].methods[m].deco != "classmethod":
        return False
    ci = self.classes[o.t]
    f = ci.methods[m]
    if f.clsdef != "":
        return True
    # A specialization of the defining template keeps that declaration's cls.
    # Its subclass-specific copies still need selection for a base-typed receiver.
    return ci.origin in self.classes and m in self.classes[ci.origin].methods and self.classes[ci.origin].methods[m].clsuse and self.classes[ci.origin].methods[m].node is f.node


def gen_cls_dispatch(self, o: Val, m: str, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    # Like instance-method dispatch, but the selected class method takes no self.
    # Capture arguments once; each concrete class owns its inherited cls binding.
    cs = [c for c in self.classes.values() if c.tag > 0 and not c.excluded and self.derives(c.name, o.t)]
    f = self.classes[o.t].methods[m]
    bound: list[Node] = []
    pos = 0
    for a in args:
        j = f.params.index(a.s) if a.kind == "kw" and a.s in f.params else pos
        t = f.ptypes[j] if j < len(f.ptypes) and j != f.vararg and j != f.kwarg else ""
        value = self.expr(a.kids[0] if a.kind == "kw" else a, t)
        if self.idhere() and numeric_identity(value.t):
            captured = Val(value.v, value.t).identity(value)
            captured.idfrom = self.dyn_id_box(value).v
            value = captured
        arg = self.vnode(value)
        bound.append(mk("kw", a.s, a.line, [arg]) if a.kind == "kw" else arg)
        if a.kind != "kw":
            pos += 1
    tag = self.mload("int", o.v)
    end = self.label()
    vals: list[Val] = []
    edges: list[str] = []
    narrow = dict(self.narrowed)
    for i in range(len(cs)):
        c = cs[i]
        nxt = self.label() if i + 1 < len(cs) else ""
        if nxt != "":
            arm = self.label()
            self.cbr(self.num_cmp("==", Val(tag, "int"), Val(str(c.tag), "int")).v, arm, nxt)
            self.place(arm)
        self.narrowed = dict(narrow)
        self.cls_bound(c.methods[m], c.name, False)
        v = self.call_fn(c.methods[m], [], bound, want, direct=True, resultsoft=resultsoft)
        if not self.term:
            vals.append(v)
            edges.append(self.cur)
            self.br(end)
        if nxt != "":
            self.place(nxt)
    self.narrowed = narrow
    return self.refl_phi(vals, edges, end, f"class method {short(o.t)}.{m}()")


def gen_cls_bound(self, f: FnInfo, c: str, obj: bool) -> None:
    # a class method that uses cls, called through class c (obj: through an object of c, which
    # may be of a class deriving from c): it is compiled for each class that has it, whose
    # name its cls reads (see inherit), so the call's class must be f's. A static or class
    # method that a class deriving from c overrides is called through c alone, as calls are
    # not dispatched on an object's class.
    if f.deco != "" and obj:
        for x in self.classes.values():
            if x.name != c and not x.excluded and self.derives(x.name, c) and f.name in x.methods and x.methods[f.name].orig is not f.orig:
                self.err(f"calling {'static' if f.deco == 'staticmethod' else 'class'} method {f.name}() on an object of {short(c)}, which may be one of {short(x.name)}, is not supported: {short(x.name)} overrides it (calls are not dispatched on the object's class; call {short(c)}.{f.name}() or {short(x.name)}.{f.name}())")
    if f.deco != "classmethod" or not f.clsuse:
        return
    k = c
    if f.clsdef != "" and c in self.classes and self.classes[c].origin in self.classes:
        # (the copy that a class under a class template has of the template's class method,
        # #1744, is called as any class's class method is: through an object only of a class
        # that no class derives from, and that has the copy. Elsewhere cls would name
        # another class, so the unsupported call must report that binding mismatch.
        # The classes that derive from a specialization's class are its template's,
        # which the source names: a specialization of one may be made after this call)
        k = self.classes[c].origin
    subs = [x.name for x in self.classes.values() if obj and x.name != k and self.derives(x.name, k)]
    if f.cls != c:
        self.err(f"calling class method {short(c)}.{f.name}() is not supported: it uses cls, and is compiled only for {short(f.cls)}, which defines it (a class that inherits it has its own only where no default value of it is evaluated when its def runs, and in the same module)")
    if len(subs) > 0:
        self.err(f"calling class method {f.name}() on an object of {short(c)}, which may be one of {short(subs[0])}, is not supported: it uses cls, which would be {short(c)} (calls are not dispatched on the object's class; call {short(c)}.{f.name}() or {short(subs[0])}.{f.name}())")

def fstring_percent(fmt: str, items: list[Node]) -> bool:
    # whether CPython 3.11+ compiles the literal fmt % (items), a tuple display, as an f-string
    # (Python/ast_opt.c's optimize_format): one %s, %r or %a for each item, with flags, and a width
    # and a precision of at most two digits, and no starred item. Each item is then evaluated
    # just before its conversion, where % evaluates them all first
    for x in items:
        if x.kind == "starred":
            return False
    n = 0
    i = 0
    while i < len(fmt):
        if fmt[i] != "%":
            i += 1
            continue
        if i + 1 < len(fmt) and fmt[i + 1] == "%":
            i += 2
            continue
        i += 1
        while i < len(fmt) and fmt[i] in "-+ #0":
            i += 1
        for part in range(2):
            if part == 1:
                if i >= len(fmt) or fmt[i] != ".":
                    break
                i += 1
            d = 0
            while i < len(fmt) and fmt[i] in "0123456789":
                i += 1
                d += 1
            if d > 2:
                return False
        if i >= len(fmt) or fmt[i] not in "sra":
            return False
        i += 1
        n += 1
    return n == len(items)

def gen_percent(self, fmt: str, rhs: Node, lit: bool) -> Val:
    # "format" % args with a constant format: each conversion becomes what format() or
    # str()/repr() of its argument gives, as CPython's printf-style formatting does. Where fmt is
    # the literal itself (lit, not a module's FMT) and args a tuple display that CPython compiles
    # as an f-string (fstring_percent), each item is evaluated just before its conversion
    items: list[Val] = []
    if rhs.kind == "tuple":
        if lit and len(rhs.kids) > 1 and fstring_percent(fmt, rhs.kids):
            return self.pformat(fmt, items, False, rhs.kids)
        for x in rhs.kids:
            items.append(self.expr(x, ""))
    else:
        v = self.expr(rhs, "")
        if v.t == "dyn" and PERCENT + "$percent_format" in self.funcs:
            # (an Any value: a tuple's items, a mapping's keys or one argument, as the run time
            # finds it, so lib's formatting of the whole format: dyn_percent)
            return self.dyn_percent(Val(self.sconst(fmt), "str"), v)
        if self.nt_wide(v):
            return self.percent_opt(fmt, v)  # (None, or its fields as they are: nt_wide)
        v = self.ntup(v)  # (a NamedTuple is a tuple: its fields are the arguments)
        if (is_tuple(unopt(v.t)) or is_vtuple(unopt(v.t))) and is_opt(v.t):
            return self.percent_opt(fmt, v)
        if is_vtuple(v.t):
            return self.pformat(fmt, [], False, [], v)  # (its items, as many as it has: pformat)
        if is_tuple(v.t):
            for i in range(len(targs(v.t))):
                items.append(self.tget(v, i))
        elif (is_dict(v.t) or (v.t in self.classes and "__getitem__" in self.classes[v.t].methods)) and ("%(" in fmt.replace("%%", "") or "%" not in fmt.replace("%%", "")):
            # (a mapping: its conversions name keys; one that none uses is no error, as in CPython)
            return self.percent_map(fmt, v)
        elif (is_list(v.t) or v.t == "bytes") and "%" not in fmt.replace("%%", ""):
            # (a list's or a bytes' __getitem__ makes it a mapping to CPython, as for any argument
            # but a tuple or a str that has one: a format without conversions uses none of it)
            return self.percent_map(fmt, v)
        elif is_dict(unopt(v.t)) and "%(" in fmt.replace("%%", ""):
            self.err("% formatting with a mapping (%(name)s) is not supported for a mapping that may be None")
        else:
            items.append(v)
    return self.pformat(fmt, items, False, [])

def gen_percent_map(self, fmt: str, v: Val) -> Val:
    # "format" % mapping with a constant format whose conversions name keys, %(key)s: each
    # takes mapping[key], looked up as its conversion comes, so a missing key raises CPython's
    # KeyError after the lookups before it; the rest of a conversion is pformat's. A key runs
    # to its closing parenthesis, parentheses inside it counted, as CPython reads it
    out: list[str] = []
    lazy: list[Node] = []
    i = 0
    while i < len(fmt):
        c = fmt[i]
        i += 1
        out.append(c)
        if c != "%":
            continue
        if i < len(fmt) and fmt[i] == "%":
            out.append("%")
            i += 1
            continue
        if i >= len(fmt) or fmt[i] != "(":
            self.err("% formatting with a mapping is only supported where every conversion names a key (%(name)s)")
        depth = 1
        j = i + 1
        while j < len(fmt) and depth > 0:
            if fmt[j] == "(":
                depth += 1
            elif fmt[j] == ")":
                depth -= 1
            j += 1
        if depth > 0:
            self.err("ValueError: incomplete format key")
        lazy.append(mk("index", "", self.line, [self.vnode(v), mk("str", fmt[i + 1 : j - 1], self.line, [])]))
        i = j
        if i < len(fmt) and fmt[i] == "%":
            # (a key with no conversion: CPython takes the next % for its conversion type)
            self.err(f"ValueError: unsupported format character '%' (0x25) at index {i}")
    return self.pformat("".join(out), [], False, lazy)

def gen_percent_opt(self, fmt: str, v: Val) -> Val:
    # "format" % t, t a tuple or None: the tuple's items are the arguments, None is one argument;
    # also t a NamedTuple that may be None, whose fields ntup reads where it is not (nt_wide)
    l1 = self.label()
    l2 = self.label()
    l3 = self.label()
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, l1, l2)
    self.place(l1)
    a = self.pformat(fmt, [Val("null", "None")], True, [])
    ph = Ins("phi", "str", "")
    if not self.term:
        self.incoming(ph, a.v, self.cur)
    self.br(l3)
    self.place(l2)
    tv = self.ntup(v, True) if v.t in self.nts else Val(v.v, unopt(v.t))
    items: list[Val] = []
    for i in range(len(targs(tv.t)) if not is_vtuple(tv.t) else 0):
        items.append(self.tget(tv, i))
    b = self.pformat(fmt, items, False, [], tv if is_vtuple(tv.t) else None)
    if not self.term:
        self.incoming(ph, b.v, self.cur)
    self.br(l3)
    self.place(l3)
    if len(ph.a) == 0:
        self.unreachable()
        return Val(self.sconst(""), "str")
    return Val(self.phi(ph), "str")

def gen_pformat(self, fmt: str, items: list[Val], rtnone: bool, lazy: list[Node], vt: Val | None = None) -> Val:
    # fmt % items; rtnone: a None among them that a conversion cannot take raises when it runs
    # (it is a tuple's place, see percent_opt), as CPython's error; lazy: the items' expressions
    # instead, each evaluated as its conversion comes (an f-string's order: percent); vt: a tuple
    # of any length (tuple[T, ...]) instead, whose items are the arguments: as CPython checks a
    # tuple's, each conversion checks that one is left when it comes, and the end that none is
    parts: list[Val] = []
    lit: list[str] = []
    count = len(lazy) if len(lazy) > 0 else len(items)
    vn = Val(self.mload('int', vt.v), "int") if vt is not None else Val("0", "int")
    used = 0
    i = 0
    while i < len(fmt):
        c = fmt[i]
        i += 1
        if c != "%":
            lit.append(c)
            continue
        if i < len(fmt) and fmt[i] == "%":
            lit.append("%")
            i += 1
            continue
        flags = ""
        while i < len(fmt) and fmt[i] in "-+ #0":
            flags += fmt[i]
            i += 1
        width = ""
        while i < len(fmt) and (fmt[i].isdigit() or fmt[i] == "*"):
            width += fmt[i]
            i += 1
        prec = ""
        if i < len(fmt) and fmt[i] == ".":
            i += 1
            prec = "."
            while i < len(fmt) and (fmt[i].isdigit() or fmt[i] == "*"):
                prec += fmt[i]
                i += 1
        while i < len(fmt) and fmt[i] in "hlL":
            i += 1
        if i >= len(fmt):
            self.err("ValueError: incomplete format")
        t = fmt[i]
        i += 1
        if "*" in width or "*" in prec:
            self.err("% formatting with a * width or precision is not supported")
        if t not in "sradiuxXoeEfFgGc":
            self.err(f"unsupported format character '{t}' ({ord(t):#x}) at index {i - 1}")
        if vt is not None:
            self.guard(self.scalar_cmp("sle", vn, Val(str(used), "int")), "TypeError: not enough arguments for format string")
            v = self.vtuple_item(vt, Val(str(used), "int"))
        elif used >= count:
            return self.fmt_error("not enough arguments for format string")
        else:
            v = self.expr(lazy[used], "") if len(lazy) > 0 else items[used]
        used += 1
        if len(lit) > 0:
            parts.append(Val(self.sconst("".join(lit)), "str"))
            lit = []
        if rtnone and v.t == "None" and t not in "sra":
            return self.fmt_error(self.nonefmt(t))
        if is_sopt(v.t) and t not in "sra":
            v = self.unwrap(v, "TypeError: " + self.nonefmt(t))
        if v.t == "dyn" and t not in "sra" and PERCENT + "$percent_format" in self.funcs:
            # (a number conversion of an Any value: lib's, of this conversion alone, as its value's
            # type is known only at run time; str(), repr() and ascii() take any value here)
            parts.append(self.dyn_percent(Val(self.sconst("%" + flags + width + prec + t), "str"), self.tuple_([v])))
            continue
        parts.append(self.conversion(v, flags, width, prec, t))
    if vt is not None:
        self.guard(self.scalar_cmp("sgt", vn, Val(str(used), "int")), "TypeError: not all arguments converted during string formatting")
    elif used < count:
        return self.fmt_error("not all arguments converted during string formatting")
    if len(lit) > 0:
        parts.append(Val(self.sconst("".join(lit)), "str"))
    return self.concat(parts)

def gen_nonefmt(self, t: str) -> str:
    # what %-conversion t (not s, r or a) raises for None
    if t == "c":
        return "%c requires int or char"
    if t in "diuxXo":
        return f"%{t} format: {'a real number' if t in 'diu' else 'an integer'} is required, not NoneType"
    return "must be real number, not NoneType"

def gen_fmt_error(self, msg: str) -> Val:
    self.raise_("TypeError", self.sconst(msg))
    return Val(self.sconst(""), "str")

def gen_str_format(self, fmt: str, m: str, args: list[Node]) -> Val:
    # "...".format(args) or "...".format_map(mapping) of a literal format: the arguments are
    # evaluated as a call evaluates them, then the format is read as CPython's str.format reads
    # it (Objects/stringlib/unicode_format.h), each field formatted in turn as it comes; an error
    # in the format, a missing argument or a bad conversion raises then, as CPython's does
    fa = FmtArgs(f"str.{m}()")
    if m == "format_map":
        if len([a for a in args if a.kind == "kw" or a.kind == "dstar"]) > 0:
            self.err("str.format_map() takes no keyword arguments")
        if len([a for a in args if a.kind == "starred"]) > 0:
            self.err("unpacking arguments into str.format_map() is not supported")
        if len(args) != 1:
            self.err(f"str.format_map() takes exactly one argument ({len(args)} given)")
        fa.kd = self.expr(args[0], "")
        fa.mapping = True
    elif not self.format_args(fa, args):
        return Val(self.sconst(""), "str")
    r = self.str_fields(fmt, 2, fa)
    return r if r.t != "" else Val(self.sconst(""), "str")

def gen_format_of(self, f: Node) -> Node:
    # FMT.format (or format_map) of a module's FMT = "..." as the literal's method (const_str);
    # any other f as it is
    if f.kind != "attr" or (f.s != "format" and f.s != "format_map"):
        return f
    o = self.const_str(f.kids[0])
    return f if o is f.kids[0] else mk("attr", f.s, f.line, [o])

def gen_const_str(self, o: Node) -> Node:
    # the literal that name o reads where it is a module's FMT = "..." (module_strs), once it is
    # read (with its checks), as a format is read before its arguments; any other o as it is
    if o.kind != "name" or o.s not in self.strglobals or not self.globread(o.s) or self.gtype(o.s) != "str":
        return o
    self.expr(o, "")
    return mk("str", self.strglobals[o.s], o.line, [])

def gen_format_args(self, fa: FmtArgs, args: list[Node]) -> bool:
    # str.format()'s arguments, evaluated into fa: the positional ones in order (* of a tuple
    # gives its items; of a list, as the last, a copy of it), then the keywords (** of a function's
    # **kwargs, of a dict display with str keys, or a copy of a dict[str, T]); False where a
    # keyword given twice raises
    line = self.line
    for a in args:
        if a.kind == "kw" or a.kind == "dstar":
            continue
        if fa.rest.t != "":
            self.err(f"unpacking a list into the arguments of {fa.who} is supported only after the other positional arguments")
        if a.kind != "starred":
            fa.pos.append(self.expr(a, ""))
            continue
        v = self.ntup(self.expr(a.kids[0], ""))
        self.line = a.line
        v = self.unwrap(v, f"TypeError: {fa.who} argument after * must be an iterable, not NoneType")
        if is_tuple(v.t):
            for i in range(len(targs(v.t))):
                fa.pos.append(self.tget(v, i))
        elif is_list(v.t):
            fa.rest = self.bmethod(v, "copy", [])
        elif is_vtuple(v.t):
            fa.rest = self.as_list(v, "format")
        elif v.t == RANGEC:
            self.notnone(v, f"TypeError: {fa.who} argument after * must be an iterable, not NoneType")
            fa.rest = self.as_list(v, "format")  # (a new list of its numbers)
        else:
            self.err(f"unpacking a {typestr(v.t)} into the arguments of {fa.who} is not supported (a tuple's or a list's items are)")
    at = 0
    while at < len(args):
        a = args[at]
        at += 1
        if a.kind == "kw":
            # (the keywords up to the next ** are all evaluated, then each name checked in turn,
            # as CPython builds a dict of them and merges it)
            run = [a]
            while at < len(args) and args[at].kind != "dstar":
                if args[at].kind == "kw":
                    run.append(args[at])
                at += 1
            vals: list[Val] = [self.expr(k.kids[0], "") for k in run]
            for j in range(len(run)):
                if not self.format_kw(fa, run[j].s, vals[j]):
                    return False
        elif a.kind == "dstar" and a.kids[0].kind == "dict" and len([i for i in range(0, len(a.kids[0].kids), 2) if a.kids[0].kids[i].kind != "str"]) == 0:
            # (**{"k": v}: its items, a later key's value replacing an earlier one's, as in the dict)
            d = a.kids[0]
            names: list[str] = []
            vals = []
            for i in range(0, len(d.kids), 2):
                v = self.expr(d.kids[i + 1], "")
                if d.kids[i].s in names:
                    vals[names.index(d.kids[i].s)] = v
                else:
                    names.append(d.kids[i].s)
                    vals.append(v)
            for j in range(len(names)):
                if not self.format_kw(fa, names[j], vals[j]):
                    return False
        elif a.kind == "dstar":
            v = self.expr(a.kids[0], "")
            if is_kw(v.t):
                names = kw_names(v.t)
                for i in range(len(names)):
                    if not self.format_kw(fa, names[i], self.tget(self.kw_tuple(v), i)):
                        return False
                continue
            self.line = a.line
            v = self.unwrap(v, f"TypeError: {fa.who} argument after ** must be a mapping, not NoneType")
            if not is_dict(v.t) or targs(v.t)[0] != "str":
                self.err(f"** of a {typestr(v.t)} into the arguments of {fa.who} is not supported (of a dict[str, T], a function's **kwargs or a dict display with str keys, it is)")
            if fa.kd.t != "":
                self.err(f"** of more than one dict into the arguments of {fa.who} is not supported")
            fa.kd = self.bmethod(v, "copy", [])
            self.format_merge(fa)
    self.line = line
    return True

def gen_format_kw(self, fa: FmtArgs, name: str, v: Val) -> bool:
    # keyword argument name=v of str.format(): CPython's TypeError (False) where an earlier one
    # has the name, and once it runs where the dict of a ** has it
    if name in fa.kwn:
        self.raise_("TypeError", self.sconst(f"{fa.who} got multiple values for keyword argument '{name}'"))
        return False
    if fa.kd.t != "":
        self.format_dup(fa, name)
    fa.kwn.append(name)
    fa.kwv.append(v)
    return True

def gen_format_dup(self, fa: FmtArgs, name: str) -> None:
    line = self.line
    has = self.expr(mk("cmp", "in", line, [mk("str", name, line, []), self.vnode(fa.kd)]), "bool")
    self.guard(has.v, f"TypeError: {fa.who} got multiple values for keyword argument '{name}'")

def gen_format_merge(self, fa: FmtArgs) -> None:
    # the keywords before a ** of a dict (fa.kd, its copy): CPython's TypeError, once it runs,
    # for the first of the dict's keys, in its order, that one of them has
    if len(fa.kwn) < 2:
        for nm in fa.kwn:
            self.format_dup(fa, nm)
        return
    line = self.line
    k = made_var("__pys_item", line)
    names = mk("tuple", "", line, [mk("str", nm, line, []) for nm in fa.kwn])
    dups = self.expr(mk("listcomp", "", line, [k, k, self.vnode(fa.kd), mk("cmp", "in", line, [k, names])]), "")
    l1 = self.label()
    l2 = self.label()
    self.cbr(self.num_cmp('!=', Val(self.mload('int', dups.v), "int"), Val("0", "int")).v, l1, l2)
    self.place(l1)
    key = self.expr(mk("index", "", line, [self.vnode(dups), mk("int", "0", line, [])]), "")
    msg = self.concat([Val(self.sconst(f"{fa.who} got multiple values for keyword argument '"), "str"), key, Val(self.sconst("'"), "str")])
    self.raise_("TypeError", msg.v)
    self.place(l2)

def gen_fmt_raise(self, kind: str, msg: str) -> Val:
    # raise kind(msg) (a KeyError's msg is the key, shown by its repr): Val("", "")
    self.raise_(kind, self.repr(Val(self.sconst(msg), "str")).v if kind == "KeyError" else self.sconst(msg))
    return Val("", "")

def gen_str_fields(self, s: str, depth: int, fa: FmtArgs) -> Val:
    # CPython's build_string: s formatted with fa's arguments, at nesting depth (2, then 1 in a
    # field's spec), its text and each field in turn (str_field); Val("", "") where it raises
    if depth <= 0:
        return self.fmt_raise("ValueError", "Max string recursion exceeded")
    parts: list[Val] = []
    n = len(s)
    i = 0
    while i < n:
        # the text up to a '{' or '}', which the same brace after it escapes (MarkupIterator_next)
        start = i
        c = ""
        while i < n and c != "{" and c != "}":
            c = s[i]
            i += 1
        brace = c == "{" or c == "}"
        ln = i - start
        if c == "}" and (i >= n or s[i] != "}"):
            return self.fmt_raise("ValueError", "Single '}' encountered in format string")
        if c == "{" and i >= n:
            return self.fmt_raise("ValueError", "Single '{' encountered in format string")
        if brace and s[i] == c:
            i += 1
            brace = False
        elif brace:
            ln -= 1
        if ln > 0:
            parts.append(Val(self.sconst(s[start : start + ln]), "str"))
        if not brace:
            continue
        # the field's name, up to a '}', ':' or '!' (not within [...]), then its conversion and
        # spec, whose braces nest (parse_field)
        j = i
        c = ""
        while i < n and c != "}" and c != ":" and c != "!":
            c = s[i]
            i += 1
            if c == "{":
                return self.fmt_raise("ValueError", "unexpected '{' in field name")
            if c == "[":
                while i < n and s[i] != "]":
                    i += 1
        name = s[j : i - 1]
        conv = ""
        spec = ""
        expand = False
        if c == "!" or c == ":":
            done = False
            if c == "!":
                if i >= n:
                    return self.fmt_raise("ValueError", "end of string while looking for conversion specifier")
                # (one character: str holds UTF-8 bytes)
                k = i + 1
                end = i + (1 if ord(s[i]) < 0xC0 else 2 if ord(s[i]) < 0xE0 else 3 if ord(s[i]) < 0xF0 else 4)
                while k < n and k < end and ord(s[k]) >= 0x80 and ord(s[k]) < 0xC0:
                    k += 1
                conv = s[i:k]
                i = k
                if i < n:
                    c = s[i]
                    i += 1
                    done = c == "}"
                    if c != "}" and c != ":":
                        return self.fmt_raise("ValueError", "expected ':' after conversion specifier")
            if not done:
                j = i
                count = 1
                while i < n and count > 0:
                    c = s[i]
                    i += 1
                    if c == "{":
                        expand = True
                        count += 1
                    elif c == "}":
                        count -= 1
                if count > 0:
                    return self.fmt_raise("ValueError", "unmatched '{' in format spec")
                spec = s[j : i - 1]
        elif c != "}":
            return self.fmt_raise("ValueError", "expected '}' before end of string")
        r = self.str_field(name, conv, spec, expand, depth, fa)
        if r.t == "":
            return r
        parts.append(r)
    return self.concat(parts)

def gen_str_field(self, name: str, conv: str, spec: str, expand: bool, depth: int, fa: FmtArgs) -> Val:
    # CPython's output_markup: the object field name gives (its argument, then each .attr and
    # [key] of it in turn), converted by conv, formatted by spec once the fields in spec are;
    # Val("", "") where it raises
    line = self.line
    j = 0
    while j < len(name) and name[j] != "." and name[j] != "[":
        j += 1
    first = name[:j]
    idx = fmt_index(first)
    if idx == -2:
        return self.fmt_raise("ValueError", "Too many decimal digits in format string")
    if first == "" or idx >= 0:
        # ({} numbers the fields automatically, {0} manually, and a format cannot do both)
        if fa.auto[0] == 0:
            fa.auto[0] = 1 if first == "" else 2
        if fa.auto[0] == 2 and first == "":
            return self.fmt_raise("ValueError", "cannot switch from manual field specification to automatic field numbering")
        if fa.auto[0] == 1 and first != "":
            return self.fmt_raise("ValueError", "cannot switch from automatic field numbering to manual field specification")
        if first == "":
            idx = fa.auto[1]
            fa.auto[1] += 1
    v = self.format_arg(first, idx, fa)
    k = j
    while k < len(name) and v.t != "":
        c = name[k]
        k += 1
        a = k
        if c == ".":
            while k < len(name) and name[k] != "." and name[k] != "[":
                k += 1
        elif c == "[":
            while k < len(name) and name[k] != "]":
                k += 1
            if k >= len(name):
                return self.fmt_raise("ValueError", "Missing ']' in format string")
            k += 1
        else:
            return self.fmt_raise("ValueError", "Only '.' or '[' may follow ']' in format field specifier")
        key = name[a:k] if c == "." else name[a : k - 1]
        ki = fmt_index(key) if c == "[" else -1
        if ki == -2:
            return self.fmt_raise("ValueError", "Too many decimal digits in format string")
        if key == "":
            return self.fmt_raise("ValueError", "Empty attribute in format string")
        # (an item's key is an int where it is digits, else a str)
        x = mk("int", str(ki), line, []) if ki >= 0 else mk("str", key, line, [])
        v = self.expr(mk("attr", key, line, [self.vnode(v)]) if c == "." else mk("index", "", line, [self.vnode(v), x]), "")
    if v.t == "":
        return v
    if conv != "" and conv != "\x00":  # (CPython's NUL, as no conversion)
        if conv != "r" and conv != "s" and conv != "a":
            cp = ord(conv[0]) if len(conv) == 1 else ord(conv[0]) & (0x3F >> (len(conv) - 1))
            for b in conv[1:]:
                cp = cp * 64 + (ord(b) & 0x3F)
            return self.fmt_raise("ValueError", f"Unknown conversion specifier {conv}" if cp > 32 and cp < 127 else f"Unknown conversion specifier \\x{cp:x}")
        fn = "__pys_repr" if conv == "r" else "__pys_str" if conv == "s" else "__pys_ascii"
        v = self.expr(mk("call", "", line, [mk("name", fn, line, []), self.vnode(v)]), "")
    sp = mk("str", spec, line, [])
    if expand:
        sv = self.str_fields(spec, depth - 1, fa)
        if sv.t == "":
            return sv
        sp = self.vnode(sv)
    return self.format_(v, sp)

def gen_format_arg(self, first: str, idx: int, fa: FmtArgs) -> Val:
    # the argument a field names: positional argument idx, else keyword first; Val("", "") where
    # there is none (CPython's IndexError or KeyError) or format_map() has no positional ones
    line = self.line
    if idx < 0:
        if first in fa.kwn:
            return fa.kwv[fa.kwn.index(first)]
        if fa.kd.t != "":
            return self.expr(mk("index", "", line, [self.vnode(fa.kd), mk("str", first, line, [])]), "")
        return self.fmt_raise("KeyError", first)
    if fa.mapping:
        return self.fmt_raise("ValueError", "Format string contains positional fields")
    if idx < len(fa.pos):
        return fa.pos[idx]
    msg = f"Replacement index {idx} out of range for positional args tuple"
    if fa.rest.t == "":
        return self.fmt_raise("IndexError", msg)
    j = idx - len(fa.pos)
    self.guard(self.num_cmp('<=', Val(self.mload('int', fa.rest.v), "int"), Val(str(j), "int")).v, "IndexError: " + msg)
    return self.expr(mk("index", "", line, [self.vnode(fa.rest), mk("int", str(j), line, [])]), "")

def gen_cat(self, a: Val, b: Val) -> Val:
    if a.v == self.sconst(""):
        return b
    return Val(self.rt("pys_str_add", "ptr", [f"ptr {a.v}", f"ptr {b.v}"]), "str")

def gen_concat(self, parts: list[Val]) -> Val:
    # the strs parts as one str (an f-string's pieces, a % format's, all made already, in
    # order), literals next to each other as one: two pieces are a str.add, three to eight a
    # str.cat, which copies each piece once, and more are joined eight at a time, then those
    # joins (each piece is copied once per level: three times up to 512 pieces). Adding them
    # one at a time would copy every prefix again, quadratic in the pieces (a dataclass's
    # __repr__ has two per field)
    ps: list[Val] = []
    run: list[str] = []  # (the literals since the last other piece; the "" at the end ends a run)
    for v in parts + [Val("", "str")]:
        if v.v.startswith("@s."):
            run.append(self.strvals[int(v.v[3:])])
            continue
        s = "".join(run)
        if s != "":
            ps.append(Val(self.sconst(s), "str"))
        run = []
        if v.v != "":
            ps.append(v)
    if len(ps) == 0:
        return Val(self.sconst(""), "str")
    while len(ps) > 1:
        out: list[Val] = []
        for j in range(0, len(ps), 8):
            g = ps[j : j + 8]
            if len(g) == 1:
                out.append(g[0])
            elif len(g) == 2:
                out.append(Val(self.rt("pys_str_add", "ptr", [f"ptr {g[0].v}", f"ptr {g[1].v}"]), "str"))
            else:
                args = [f"i64 {len(g)}"] + [f"ptr {x.v}" for x in g] + ["ptr null"] * (8 - len(g))
                out.append(Val(self.rt("pys_str_cat", "ptr", args), "str"))
        ps = out
    return ps[0]

def gen_conversion(self, v: Val, flags: str, width: str, prec: str, t: str) -> Val:
    # one %-conversion of v, as a format() spec: '-' left-aligns, '0' pads numbers with
    # zeros after the sign, '+' and ' ' are the sign options, '#' the alternate form
    if t == "s" or t == "r" or t == "a":
        sv = self.to_str(v) if t == "s" else self.repr(v) if t == "r" else Val(self.rt("pys_ascii", "ptr", [f"ptr {self.repr(v).v}"]), "str")
        if width == "" and prec == "":
            return sv
        return self.format_(sv, mk("str", ("<" if "-" in flags else ">") + width + prec, self.line, []))
    if v.t in self.classes and t != "c":
        # A number's conversion asks an object for it: %d for its __int__(), else its
        # __index__(); %x, %X and %o for its __index__(); %e, %f and %g for its __float__(), else
        # its __index__(). Every argument is evaluated before the first conversion.
        methods = self.classes[v.t].methods
        asked = "__int__" if t in "diu" else "__float__" if t not in "xXo" else "__index__"
        asked = asked if asked in methods else "__index__" if "__index__" in methods else ""
        if asked != "":
            self.notnone(v, f"TypeError: %{t} format: {'a real number' if t in 'diu' else 'an integer'} is required, not NoneType" if t in "diuxXo" else "TypeError: must be real number, not NoneType")
            r = self.protocol(v, asked, [])
            if asked == "__float__" and r.t != "float":
                self.err(f"{tname(v.t)}.__float__ returned non-float (type {tname(r.t)})")
            if asked != "__float__" and r.t != "int" and r.t != "bool" and r.t != BIG:
                self.err(f"{asked} returned non-int (type {tname(r.t)})")
            v = r
    if t == "c":
        # one character, of a str or a code point (a precision, flags but '-' change nothing)
        if v.t in self.classes and "__index__" in self.classes[v.t].methods:
            v = self.index_of(v, "TypeError: %c requires int or char")
        if unopt(v.t) == "str":
            v = self.unwrap(v, "TypeError: %c requires int or char")
        if v.t == BIG:
            # (past 64 bits, no code point: CPython's error for one out of range)
            self.guard(self.scalar("xor", [Val(self.big_fits([v]), "bool"), Val("true", "bool")]), "OverflowError: %c arg not in range(0x110000)")
            v = self.big_lo(v)
        v = v if v.t == "str" else self.as_int(v)
        if v.t != "str" and v.t != "int":
            self.err("%c requires int or char")
        cv = Val(self.rt("pys_pct_char" if v.t == "str" else "pys_pct_chr", "ptr", [f"{lt(v.t)} {v.v}"]), "str")
        return cv if width == "" else self.format_(cv, mk("str", ("<" if "-" in flags else ">") + width, self.line, []))
    spec = "<" if "-" in flags else ""
    spec += "+" if "+" in flags else " " if " " in flags else ""
    spec += "#" if "#" in flags else ""
    spec += "0" if "0" in flags and "-" not in flags else ""
    spec += width
    if t == "d" or t == "i" or t == "u" or t == "x" or t == "X" or t == "o":
        if prec != "":
            self.err(f"%{t} with a precision is not supported")
        if v.t == "float" and (t == "d" or t == "i" or t == "u"):
            v = Val(self.rt("pys_f2i", "i64", [f"double {v.v}"]), "int")  # %d truncates a float, as int() does
        v = v if v.t == BIG else self.as_int(v)  # (a promoting int's own digits: format_)
        if v.t != "int" and v.t != BIG:
            self.err(f"%{t} format: {'a real number' if t in 'diu' else 'an integer'} is required, not {tname(v.t)}")
        return self.format_(v, mk("str", spec + ("d" if t == "i" or t == "u" else t), self.line, []))
    v = self.as_float(v if v.t == BIG else self.as_int(v))
    if v.t != "float":
        self.err(f"must be real number, not {tname(v.t)}")
    return self.format_(v, mk("str", spec + (prec if prec != "" else ".6") + t, self.line, []))

def gen_format_(self, v: Val, spec: Node) -> Val:
    # format(v, spec), as an f-string field computes it; spec is a str or an f-string node, or
    # format()'s argument
    if self.dyn_policy(self.line) and self.refl_builtin_class(v.t) != "":
        v = self.dyn_box(v)
    elif self.refl_builtin_class(v.t) != "":
        v = self.class_value_builtin(v)  # (a builtin class named: its class object)
    empty = spec.kind == "str" and spec.s == ""
    if v.t == "dyn":
        # by its box's type (dynamic.py): a boxed class's __format__, else str() for an empty spec
        # and runtime.c's formatting of a number or a str for another (TypeError for other values)
        sv = Val(self.sconst(""), "str") if empty else self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        return self.dyn_format(v, sv)
    if self.is_iface(v.t):
        # (its object's class's __format__, or str() for an empty spec: interfaces.py)
        sv = Val(self.sconst(""), "str") if empty else self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        return self.iface_format(v, sv)
    if v.t in self.classes and self.classes[v.t].tag > 0:
        cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, v.t)]
        if any(["__format__" in c.methods for c in cs]):
            # A subclass's __format__ takes precedence over the object's str fallback,
            # even with an empty spec. Evaluate a computed spec once before dispatch.
            sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
            nonempty = self.num_cmp('!=', Val(self.mload('int', sv.v), "int"), Val('0', "int")).v
            absent = self.label()
            present = self.label()
            done = self.label()
            ph = Ins("phi", "str", "")
            self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, absent, present)
            self.place(absent)
            self.guard(nonempty, "TypeError: unsupported format string passed to NoneType.__format__")
            self.incoming(ph, self.sconst("None"), self.cur)
            self.br(done)
            self.place(present)
            tag = self.mload('int', v.v)
            for i in range(len(cs)):
                ci = cs[i]
                nxt = self.label() if i + 1 < len(cs) else ""
                if nxt != "":
                    arm = self.label()
                    self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(ci.tag), "int")).v, arm, nxt)
                    self.place(arm)
                obj = Val(v.v, ci.name)
                if "__format__" in ci.methods:
                    text = self.coerce(self.call_fn(ci.methods["__format__"], [obj, sv], [], direct=True), "str", "__format__()'s result")
                else:
                    self.guard(nonempty, f"TypeError: unsupported format string passed to {tname(ci.name)}.__format__")
                    text = self.to_str(obj)
                if not self.term:
                    self.incoming(ph, text.v, self.cur)
                    self.br(done)
                if nxt != "":
                    self.place(nxt)
            self.place(done)
            return Val(self.phi(ph), "str")
    if v.t in self.classes and "__format__" in self.classes[v.t].methods:
        sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        if v.v not in self.nn:
            # None's own __format__ accepts only an empty spec
            self.guard(self.ptr_cmp('==', v, Val('null', 'None')).v, "TypeError: unsupported format string passed to NoneType.__format__")
        return self.call_fn(self.classes[v.t].methods["__format__"], [v, sv], [])
    if self.object_union(v.t):
        # A union that holds objects beside scalars: value and spec run once, then the member
        # the tag selects formats itself, an object by its __format__, which an empty spec
        # calls too (or raises, as it would alone). None's own accepts only an empty spec.
        sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        end = self.label()
        ph = Ins("phi", "str", "")
        if v.v not in self.nn:
            none = self.label()
            some = self.label()
            self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, none, some)
            self.place(none)
            self.guard(self.num_cmp('!=', Val(self.mload('int', sv.v), "int"), Val('0', "int")).v, "TypeError: unsupported format string passed to NoneType.__format__")
            self.incoming(ph, self.sconst("None"), self.cur)
            self.br(end)
            self.place(some)
        members = umembers(unopt(v.t))
        for i in range(len(members)):
            nxt = self.label() if i + 1 < len(members) else ""
            if nxt != "":
                arm = self.label()
                self.cbr(self.utest(Val(v.v, unopt(v.t)), [members[i]], False), arm, nxt)
                self.place(arm)
            # (an object formats itself, and so does a builtin family's plain list or dict, which
            # is no scalar (#2118); a scalar's box goes whole to the runtime: scalar_view)
            member = self.uget(Val(v.v, unopt(v.t)), members[i]) if members[i] in self.classes or bfamily(self, v.t) != "" else self.scalar_view(v)
            text = self.format_(member, spec if empty else self.vnode(sv))
            if not self.term:
                self.incoming(ph, text.v, self.cur)
                self.br(end)
            if nxt != "":
                self.place(nxt)
        self.place(end)
        return Val(self.phi(ph), "str")
    if empty:
        return self.to_str(v)
    if v.t == BIG:
        # (a promoting int's digits, in the spec's base, for runtime.py's int formatting: bigints.py)
        sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        return Val(self.rt("pys_big_format", "ptr", [f"i64 {self.big_lo(v).v}", f"ptr {self.big_hi(v).v}", f"ptr {sv.v}"]), "str")
    if is_union(unopt(v.t)):
        # Both value and spec run once, before the selected native member formats
        # or raises. A nonempty spec is legal for some members and not for others.
        sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        if COMPLEXC in umembers(unopt(v.t)):
            # (a complex number formats by its class's __format__, which runtime.c's pys_format does
            # not call: chosen by its tag first)
            hit = self.label()
            other = self.label()
            done = self.label()
            ph = Ins("phi", "str", "")
            self.cbr(self.utest(v, [COMPLEXC], is_opt(v.t)), hit, other)
            self.place(hit)
            text = self.call_fn(self.classes[COMPLEXC].methods["__format__"], [self.uget(Val(v.v, unopt(v.t)), COMPLEXC), sv], [], direct=True)
            self.incoming(ph, text.v, self.cur)
            self.br(done)
            self.place(other)
            text = Val(self.rt("pys_format", "ptr", ["i64 " + self.to_slot(v), f"ptr {self.sconst(self.desc(v.t, 'repr'))}", f"ptr {sv.v}"]), "str")
            self.incoming(ph, text.v, self.cur)
            self.br(done)
            self.place(done)
            return Val(self.phi(ph), "str")
        return Val(self.rt("pys_format", "ptr", ["i64 " + self.to_slot(v), f"ptr {self.sconst(self.desc(v.t, 'repr'))}", f"ptr {sv.v}"]), "str")
    if v.t == "None":
        if spec.kind == "str":
            self.err("unsupported format string passed to NoneType.__format__")
        # a computed spec runs, as for any value: str(None) when it turns out empty, else TypeError
        sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        self.guard(self.num_cmp('!=', Val(self.mload('int', sv.v), "int"), Val('0', "int")).v, "TypeError: unsupported format string passed to NoneType.__format__")
        return self.to_str(v)
    if v.t == BIGOPT:
        # (None's __format__ accepts only an empty spec, a promoting int's formats its digits: bigints.py)
        sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        some = self.label()
        none = self.label()
        end = self.label()
        ph = Ins("phi", "str", "")
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, none, some)
        self.place(none)
        self.guard(self.num_cmp('!=', Val(self.mload('int', sv.v), "int"), Val('0', "int")).v, "TypeError: unsupported format string passed to NoneType.__format__")
        self.incoming(ph, self.sconst("None"), self.cur)
        self.br(end)
        self.place(some)
        b = self.big_unbox(v)
        r = Val(self.rt("pys_big_format", "ptr", [f"i64 {self.big_lo(b).v}", f"ptr {self.big_hi(b).v}", f"ptr {sv.v}"]), "str")
        self.incoming(ph, r.v, self.cur)
        self.br(end)
        self.place(end)
        return Val(self.phi(ph), "str")
    if is_opt(v.t):
        # None's __format__ accepts only an empty spec, the value's its own (the runtime checks)
        if spec.kind == "str" and unopt(v.t) != "str" and not is_sopt(v.t):
            self.err(f"unsupported format string passed to {tname(unopt(v.t))}.__format__")
        sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        return Val(self.rt("pys_format", "ptr", ["i64 " + self.to_slot(v), f"ptr {self.sconst(self.desc(v.t, 'repr'))}", f"ptr {sv.v}"]), "str")
    if v.t in self.classes or v.t == "file" or v.t == "exc" or (is_tuple(v.t) and BIG in v.t):
        if spec.kind == "str":
            self.err(f"unsupported format string passed to {tname(v.t)}.__format__")
        # a computed spec: str(v) when it turns out empty, TypeError otherwise
        sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
        self.guard(self.num_cmp('!=', Val(self.mload('int', sv.v), "int"), Val('0', "int")).v, f"TypeError: unsupported format string passed to {tname(v.t)}.__format__")
        return self.to_str(v)
    if spec.kind == "str" and not self.isnum(v.t) and v.t != "str":
        self.err(f"unsupported format string passed to {tname(v.t)}.__format__")
    sv = self.coerce(self.expr(spec, "str"), "str", "format()'s spec")
    d = self.sconst(self.desc(v.t, "repr"))
    return Val(self.rt("pys_format", "ptr", ["i64 " + self.to_slot(v), f"ptr {d}", f"ptr {sv.v}"]), "str")

def gen_slice_bound(self, x: Node, dvs: list[Val], fold: bool = False) -> str:
    # a slice's start or stop: an int, or the runtime's marker of an omitted bound (-2**63), which
    # an explicit None is too; with fold, True and False are the constants 1 and 0. An Any value
    # goes to dvs, and its place, ?<index>, to slice_dyn, which converts it
    if x.kind == "omit":
        return "-9223372036854775808"
    bv = self.expr(x, "int")
    if bv.t == "None":
        return "-9223372036854775808"
    if fold and bv.t == "bool" and (bv.v == "true" or bv.v == "false"):
        return "1" if bv.v == "true" else "0"
    if is_sopt(bv.t):
        return self.optbound(bv)  # (None: omitted)
    if bv.t == "dyn" or (bv.t in self.classes and "__index__" in self.classes[bv.t].methods):
        dvs.append(bv)
        return f"?{len(dvs) - 1}"  # (an Any value's or an object's, which slice_dyn converts)
    # a given bound of -2**63 clamps exactly like -2**63 + 1, which is not the marker
    bd = self.coerce(self.as_int(bv), "int").v  # (as ival)
    if bd.startswith("%"):
        bd = self.select(self.num_cmp('==', Val(bd, "int"), Val('-9223372036854775808', "int")).v, Val("-9223372036854775807", "int"), Val(bd, "int"))
    elif bd == "-9223372036854775808":
        bd = "-9223372036854775807"
    return bd

def gen_slice_step(self, x: Node, dvs: list[Val], fold: bool = False) -> str:
    # a slice's step: an int, 1 where it is omitted or None (the runtime raises CPython's
    # ValueError for 0, and takes -2**63 as -(2**63 - 1)); dvs and fold as for slice_bound
    if x.kind == "omit":
        return "1"
    bv = self.expr(x, "int")
    if bv.t == "None":
        return "1"
    if fold and bv.t == "bool" and (bv.v == "true" or bv.v == "false"):
        return "1" if bv.v == "true" else "0"
    if is_sopt(bv.t):
        return self.optint(bv, "1")
    if bv.t == "dyn" or (bv.t in self.classes and "__index__" in self.classes[bv.t].methods):
        dvs.append(bv)
        return f"?{len(dvs) - 1}"  # (an Any value's or an object's, which slice_dyn converts)
    return self.coerce(self.as_int(bv), "int").v

def gen_slice_dyn(self, ss: list[str], dvs: list[Val]) -> None:
    # the start, stop and step ss of a typed sequence's slice, all evaluated, where the receiver is
    # no None: those that are Any values or objects with __index__, ?<index> into dvs
    # (slice_bound), converted as CPython's PySlice_Unpack converts them once the slice is made,
    # the step first, and its 0's ValueError before a bound's TypeError (dynamic.py)
    if len(dvs) == 0:
        return
    if ss[2].startswith("?"):
        ss[2] = self.slice_late(dvs[int(ss[2][1:])], False)
    if ss[0].startswith("?") or ss[1].startswith("?"):
        self.slice_check(ss[2])
    for i in range(2):
        if ss[i].startswith("?"):
            ss[i] = self.slice_late(dvs[int(ss[i][1:])], True)

def gen_slice_late(self, v: Val, bound: bool) -> str:
    # a slice's start or stop (bound) or step that slice_dyn converts: an Any value's, or an
    # object's __index__(), where None is an omitted one as it is in CPython
    if v.t == "dyn":
        return self.dyn_bound(v, bound)
    omitted = "-9223372036854775808" if bound else "1"
    e0 = self.cur
    call = self.label()
    end = self.label()
    self.cbr(self.isnull(v), end, call)
    self.place(call)
    self.nn[v.v] = True
    r = self.coerce(self.as_int(self.index_of(v, "TypeError: slice indices must be integers or None or have an __index__ method")), "int")
    given = r.v
    if bound:
        # (a given bound of -2**63 clamps exactly like -2**63 + 1, which is not the marker)
        given = self.select(self.num_cmp("==", r, Val(omitted, "int")).v, Val("-9223372036854775807", "int"), r)
    e1 = self.cur
    self.br(end)
    self.place(end)
    ph = Ins("phi", "int", "")
    self.incoming(ph, omitted, e0)
    self.incoming(ph, given, e1)
    return self.phi(ph)

def gen_slice_tuple(self, o: Val, bnd: list[str], step: str) -> Val:
    # o[lo:hi:st] of a fixed-shape tuple or a NamedTuple (a plain tuple of its fields, as in
    # CPython), where o is not None: with constant bounds, the tuple of the items they select,
    # whose types are known; otherwise the empty tuple is empty, and one of a single item type that
    # a runtime-length tuple can hold gives a tuple[T, ...]
    if o.t in self.nts:
        self.notnone(o, "TypeError: 'NoneType' object is not subscriptable")
        o = self.ntup(o, True)
    ts = targs(o.t)
    if all(not x.startswith("%") for x in bnd + [step]):
        if int(step) == 0:
            self.guard("true", "ValueError: slice step cannot be zero")
            return self.tuple_([])
        ix = slice_items(int(bnd[0]), int(bnd[1]), int(step), len(ts))
        if ix == list(range(len(ts))):
            return o  # (all of a tuple is the tuple itself, as in CPython)
        return self.tuple_([self.tget(o, i) for i in ix])
    if len(ts) == 0:
        self.slice_check(step)  # (*args of a call without extra arguments)
        return o
    ts = [x.replace(BIG, "int") for x in ts]  # (a tuple[int, ...] holds 64-bit ints: bigints.py)
    if any(x != ts[0] for x in ts) or unopt(ts[0]) not in ["int", "float", "bool", "str"]:
        self.err(f"slicing a {typestr(o.t)} by bounds or a step other than integer literals is not supported: the types of the items it selects would not be known (use literals, or a tuple[T, ...] of int, float, bool or str items)")
    vt = self.coerce(o, self.ctype("vtuple", [ts[0]]))
    return Val(self.rt("pys_vtuple_slice", "ptr", [f"ptr {vt.v}", f"i64 {bnd[0]}", f"i64 {bnd[1]}", f"i64 {step}"]), vt.t)

def gen_optbound(self, v: Val) -> str:
    # a slice bound that is an int | None: None is an omitted bound (the runtime's marker -2**63,
    # which a given bound of -2**63 is not: it clamps exactly like -2**63 + 1)
    e0 = self.cur
    l1 = self.label()
    l2 = self.label()
    self.cbr(self.ptr_cmp('!=', v, Val('null', 'None')).v, l1, l2)
    self.place(l1)
    bd = self.as_int(self.deref(v)).v
    bd = self.select(self.num_cmp('==', Val(bd, "int"), Val('-9223372036854775808', "int")).v, Val("-9223372036854775807", "int"), Val(bd, "int"))
    e1 = self.cur
    self.br(l2)
    self.place(l2)
    ph = Ins("phi", "int", "")
    self.incoming(ph, "-9223372036854775808", e0)
    self.incoming(ph, bd, e1)
    return self.phi(ph)

def gen_optint(self, v: Val, none: str) -> str:
    # an int | None or bool | None as an int, None giving the int constant none
    e0 = self.cur
    l1 = self.label()
    l2 = self.label()
    self.cbr(self.ptr_cmp('!=', v, Val('null', 'None')).v, l1, l2)
    self.place(l1)
    n = self.as_int(self.deref(v)).v
    e1 = self.cur
    self.br(l2)
    self.place(l2)
    ph = Ins("phi", "int", "")
    self.incoming(ph, none, e0)
    self.incoming(ph, n, e1)
    return self.phi(ph)

def gen_numkey(self, v: Val, t: str) -> list[str]:
    # number v (an int, float or bool) as the item of a list[t] (t another of them) that equals it,
    # for in, count(), index() and remove(): [its value, whether there is one ("true": always)].
    # No int equals 2.5 or nan, no float 2**53 + 1, no bool 2
    if v.t == "bool":
        return [self.as_float(v).v if t == "float" else self.as_int(v).v, "true"]
    if t == "float":
        fv = self.as_float(v).v
        if not v.v.startswith("%") and -9007199254740992 <= int(v.v) <= 9007199254740992:
            return [fv, "true"]
        inr = self.scalar_cmp('olt', Val(fv, 'float'), Val(fbits('9223372036854775808.0'), 'float'))  # (2**63, where an int's float may round to)
        back = self.select(inr, Val(self.scalar_cast('fptosi', Val(fv, 'float'), 'int'), "int"), Val("0", "int"))
        exact = self.num_cmp("==", Val(back, "int"), Val(v.v, "int")).v
        return [fv, self.scalar('and', [Val(inr, 'bool'), Val(exact, 'bool')])]
    iv = v.v
    ok = "true"
    if v.t == "float":
        lo = self.scalar_cmp('oge', Val(v.v, 'float'), Val(fbits('-9223372036854775808.0'), 'float'))
        inr = self.scalar('and', [Val(lo, 'bool'), Val(self.scalar_cmp('olt', Val(v.v, 'float'), Val(fbits('9223372036854775808.0'), 'float')), 'bool')])
        iv = self.select(inr, Val(self.scalar_cast('fptosi', Val(v.v, 'float'), 'int'), "int"), Val("0", "int"))
        back = self.scalar_cast('sitofp', Val(iv, 'int'), 'float')
        ok = self.scalar('and', [Val(inr, 'bool'), Val(self.scalar_cmp('oeq', Val(back, 'float'), Val(v.v, 'float')), 'bool')])
    if t == "bool":
        b01 = self.int_ucmp('<', Val(iv, "int"), Val('2', "int")).v
        ok = b01 if ok == "true" else self.scalar('and', [Val(ok, 'bool'), Val(b01, 'bool')])
        iv = self.scalar_cast('trunc', Val(iv, 'int'), 'bool')
    return [iv, ok]

def bind_names(n: Node, env: dict[str, Node]) -> Node | None:
    # a copy of expression n whose reads of env's names are env's nodes (a copy of each); None
    # where n has its own scopes or bindings (a lambda, comprehension or := in it)
    if n.kind in ["lambda", "listcomp", "setcomp", "dictcomp", "nestedcomp", "asynccomp", "walrus"]:
        return None
    if n.kind == "name" and n.s in env:
        return clone(env[n.s]) if env[n.s].kind != "val" else env[n.s]
    c = Node(n.kind, n.s, n.line)
    c.chk = n.chk
    c.mchk = n.mchk
    c.depth = n.depth
    for k in n.kids:
        x = bind_names(k, env)
        if x is None:
            return None
        c.kids.append(x)
    return c

def gen_iter_static(self, n: Node) -> str:
    # the type of a variable or of a field of the method's own object (self.k), which reading
    # it cannot change, or ""
    f = self.curfn
    if n.kind == "attr" and n.kids[0].kind == "name" and takes_self(f) and n.kids[0].s == f.params[0] and n.kids[0].s in self.ltype and f.cls in self.classes:
        return self.classes[f.cls].ftypes.get(n.s, "")
    return self.static_type(n) if n.kind == "name" else ""

def gen_unroll(self, g: Node, every: bool = False) -> list[Node] | None:
    # [e for t in xs], or the generator expression, whose items a fixed tuple xs of items of
    # different types (or, in a class that specializes on literals, of constants), or a
    # **kwargs record's items() or values() of different types, supply: an expression e for
    # each item, with t bound to it (xs evaluated once, first); else None
    if g.kind != "listcomp" or len(g.kids) != 3:
        return None
    it = g.kids[2]
    c = self.const_of(it, {}, True) if self.lit_context() else None
    items: list[Node] = []
    fns = self.refl_dc_names(it)
    cns = self.refl_const_names(it) if fns is None and g.kids[1].kind == "name" and refl_reflective(g.kids[0], g.kids[1].s) and self.refl_dir_of(it) is None else None
    if fns is not None:
        items = [mk("dcfield", x, it.line, []) for x in fns]  # (dataclasses.fields(X): reflection.py)
    elif cns is not None and len(cns) > 0:
        if it.kind == "name":
            self.expr(it, "")  # (its read checks it is assigned)
        items = [mk("str", x, it.line, []) for x in cns]  # (constant attribute names: reflection.py)
    elif c is not None and c.kind == "tuple":
        items = c.kids
    elif it.kind == "call" and len(it.kids) == 1 and it.kids[0].kind == "attr" and (it.kids[0].s == "items" or it.kids[0].s == "values") and is_kw(self.iter_static(it.kids[0].kids[0])):
        t = self.iter_static(it.kids[0].kids[0])
        if not every and len([x for x in kw_types(t) if x != kw_types(t)[0]]) == 0:
            return None  # (of one type: the loop's)
        v = self.kw_tuple(self.expr(it.kids[0].kids[0], ""))
        for j in range(len(kw_names(t))):
            x = self.vnode(self.tget(v, j))
            items.append(mk("tuple", "", it.line, [mk("str", kw_names(t)[j], it.line, []), x]) if it.kids[0].s == "items" else x)
    else:
        t = self.iter_static(it)
        if (not every or t != "") and (not is_tuple(t) or (not every and len([x for x in targs(t) if x != targs(t)[0]]) == 0)):
            return None  # (of one type: the loop's, but for tuple(), whose result is fixed)
        v = self.expr(it, "")
        if not is_tuple(v.t):
            return None
        items = [self.vnode(self.tget(v, j)) for j in range(len(targs(v.t)))]
    out: list[Node] = []
    tgt = g.kids[1]
    for x in items:
        env: dict[str, Node] = {}
        if tgt.kind == "name":
            env[tgt.s] = x
        elif tgt.kind == "tuple" and x.kind == "tuple" and len(tgt.kids) == len(x.kids) and len([y for y in tgt.kids if y.kind != "name"]) == 0:
            for j in range(len(tgt.kids)):
                env[tgt.kids[j].s] = x.kids[j]
        else:
            self.err("a comprehension over a tuple of items of different types needs a name, or names for each pair of items(), as its target")
        e = bind_names(g.kids[0], env)
        if e is None:
            self.err("a comprehension over a tuple of items of different types cannot hold a lambda, comprehension or := expression")
        # self.err() exits; self stays untyped for self-hosted specialization.
        out.append(e)  # type: ignore[arg-type]
    return out

def gen_dict_merge(self, n: Node, want: str) -> Val:
    # {**a, "k": v, **b}, in CPython's order: of **kwargs records and str keys, the record of
    # the merged keyword arguments, each name where it first appears with the last value given;
    # of dicts of one type, a new dict that each ** updates once its operand is evaluated
    names: list[str] = []
    vals: list[Val] = []
    pairs: list[Val] = []  # (the keys and values before the first **, and their nodes)
    keys: list[Node] = []
    r = Val("", "")  # (the dict, once a ** of a dict decides it)
    kw = False
    i = 0
    while i < len(n.kids):
        x = n.kids[i]
        if x.kind != "dstar":
            if r.t != "":
                kv = targs(r.t)
                key = self.store_key(self.expr(x, kv[0]), kv[0])
                ks = self.to_slot(key)
                self.dict_store(r.v, ks, self.list_hold(self.expr(n.kids[i + 1], kv[1]), kv[1]), kv)
            elif kw and x.kind != "str":
                self.err("a key of a dict display with ** of a **kwargs record must be a str literal")
            elif kw:
                names.append(x.s)
                vals.append(self.expr(n.kids[i + 1], ""))
            else:
                keys.append(x)
                pairs.append(self.expr(x, ""))
                pairs.append(self.expr(n.kids[i + 1], ""))
            i += 2
            continue
        v = self.bdecay(self.expr(x.kids[0], want if is_dict(want) and r.t == "" else r.t), BITER)  # ({**o}: a dict subclass's items, builtin_bases.py)
        self.line = x.line
        if not kw and (want == "dyn" or want == "dict[dyn,dyn]") and is_dict(unopt(v.t)) and unopt(v.t) != "dict[dyn,dyn]" and (r.t == "" or r.t == "dict[dyn,dyn]"):
            # (a display that flows into Any storage holds Any items: a typed dict's entries are
            # merged as their boxes, from a new dict of them, where its keys hash without the
            # program's code; the dict itself is unchanged)
            v = self.dyn_fresh_items(self.unwrap(v, "TypeError: 'NoneType' object is not a mapping"))
        if is_kw(v.t) and r.t == "" and len([k for k in keys if k.kind != "str"]) == 0:
            if not kw:
                kw = True
                for j in range(len(keys)):
                    names.append(keys[j].s)
                    vals.append(pairs[2 * j + 1])
            for j in range(len(kw_names(v.t))):
                names.append(kw_names(v.t)[j])
                vals.append(self.tget(self.kw_tuple(v), j))
        elif not kw and is_dict(unopt(v.t)) and (r.t == "" or unopt(v.t) == r.t):
            v = self.unwrap(v, "TypeError: 'NoneType' object is not a mapping")
            if r.t == "":
                kv = targs(v.t)
                r = Val(self.rt("pys_dict_new_atomic" if atomic_dict(v.t) else "pys_dict_new", "ptr", [f"i64 {self.key_kind(kv[0], True)}", "i64 0"], t=v.t), v.t)
                for j in range(0, len(pairs), 2):
                    ks = self.to_slot(self.store_key(pairs[j], kv[0]))
                    self.dict_store(r.v, ks, self.list_hold(pairs[j + 1], kv[1]), kv)
            self.rt("pys_dict_update", "void", [f"ptr {r.v}", f"ptr {v.v}"], self.key_fx(targs(r.t)[0]))
        else:
            self.err(f"** of a {typestr(v.t)} in a dict display is not supported: of a function's **kwargs (with str keys), or of dicts of one type, it is")
        i += 1
    if r.t != "":
        return r
    # a name given again keeps its first place and takes its last value, as in a dict
    out: list[str] = []
    outv: list[Val] = []
    for j in range(len(names)):
        if names[j] in out:
            outv[out.index(names[j])] = vals[j]
        else:
            out.append(names[j])
            outv.append(vals[j])
    return self.kw_record(out, outv)

def gen_tuple_(self, vals: list[Val]) -> Val:
    t = self.ctype("tuple", [v.t for v in vals])
    p = self.alloc_fixed(t).v
    # Split the canonical layout once. It can differ from the input types, and
    # reparsing a large nested tuple for each slot dominated compile-limits (#2035).
    ts = targs(t)
    for i in range(len(vals)):
        self.tput(Val(p, t), i, vals[i], ts)
    return Val(p, t)

def gen_list_const(self, n: Node, vals: list[Val], t: str) -> Val:
    # Large all-scalar literal displays copy immutable data into a fresh atomic item array.
    # Keep small displays, pointer-bearing items and graphs with numeric identity or promoting
    # ints on the ordinary path. All items have already passed the usual typing/coercion rules.
    if len(vals) < 32 or self.rtmode or dynamic_program() or int_lists() or not atomic_list(t):
        return Val("", "")
    for j in range(len(vals)):
        e = n.kids[j]
        if e.kind == "unary" and e.s == "-":
            e = e.kids[0]
        v = vals[j]
        ok = (e.kind == "int" and v.t == "int" and v.lit and int_fits(v.v)) or (e.kind == "float" and v.t == "float" and v.lit and fconst(v.v)) or (e.kind in ["True", "False"] and v.t == "bool" and v.v in ["true", "false"])
        if not ok or v.t != elem(t):
            return Val("", "")
    key = t + "(" + ",".join([v.v for v in vals]) + ")"
    if key not in self.lconsts:
        d = Data("listdata", f"@lc.{len(self.lconsts)}")
        d.items = [Val(v.v, v.t) for v in vals]
        self.consts.append(d)
        self.lconsts[key] = d.name
    return Val(self.rt("pys_list_from_const", "ptr", [f"ptr {self.lconsts[key]}", f"i64 {len(vals)}"], t=t), t)

def gen_vtuple_make(self, vals: list[Val], t: str) -> Val:
    # Already evaluated and coerced homogeneous items. Keep their native types,
    # including references, until lowering allocates the final scanned VTuple.
    # This is also the copy boundary for an existing fixed tuple: it never edits
    # or reinterprets the source tuple's storage.
    if self.rtmode and self.curfn.ll == "@pys_alloc":
        self.err("pys_alloc() implements an operation that it uses: write it without that operation")
    kind = self.list_id_kind(self.ctype("list", [targs(t)[0]]))
    boxes = [self.dyn_id_arg(v) for v in vals] if kind != 0 else []
    self.runtime("pys_alloc")
    i = Ins("vtuple.make", t, "")
    i.a = vals
    self.put(i, 1)
    result = Val(tmpname(i.r[0]), t)
    for j in range(len(boxes)):
        self.rt("pys_vtuple_set_identity", "void", [f"ptr {result.v}", f"i64 {j}", f"ptr {boxes[j].v}", f"i64 {kind}"])
    return result

def gen_vtuple_item(self, o: Val, index: Val) -> Val:
    et = targs(o.t)[0]
    kind = self.list_id_kind(self.ctype("list", [et]))
    if kind != 0 and not self.fn.build.scalar_reads:
        box = self.rt("pys_vtuple_get_identity", "ptr", [f"ptr {o.v}", f"i64 {index.v}", f"i64 {kind}"])
        if is_opt(et):
            value = self.from_slot(self.rt("pys_vtuple_get", "i64", [f"ptr {o.v}", f"i64 {index.v}"]), et)
            value.idfrom = box
            return value
        return self.dyn_unbox(Val(box, "dyn"), et)
    return self.from_slot(self.rt("pys_vtuple_get", "i64", [f"ptr {o.v}", f"i64 {index.v}"]), et)

def gen_tuple_const(self, n: Node, vals: list[Val]) -> Val:
    # a tuple display of literals that the source writes (n.src), whose items are vals: the
    # constant that CPython's compiler makes of it, which each run of the display is. Its
    # compiler merges equal constants of one module, telling 1 from True and 1.0, and 0.0
    # from -0.0, as the items' types and bits here do; the empty tuple is one object
    # everywhere. Immutable module data (Data "tuple") of literals, static strings and such
    # constants, which the collector need not scan. A promoting int item is its 64-bit
    # literal there, as a tuple of 64-bit ints is a tuple of promoting ints as it is
    # (big_tuple_view), so both are one constant; but not -2**63, whose slot would say to read
    # an Mpz word. Val("", "") where an item is no such literal: a box, a dynamic value
    if not n.src or self.rtmode or not tuple_literal(n):
        return Val("", "")
    items: list[Val] = []
    keys: list[str] = []
    for i in range(len(vals)):
        v = vals[i]
        x = n.kids[i].kids[0] if n.kids[i].kind == "unary" else n.kids[i]
        if x.kind == "tuple":
            ok = v.v in self.tconstdata
        elif x.kind == "int":
            if v.t == BIG:
                v = self.expr(n.kids[i], "")  # (its 64-bit literal, as it is but where the module promotes)
            ok = v.t == "int" and v.lit and int_fits(v.v) and (vals[i].t != BIG or v.v != TSLOT_BIG)
        elif x.kind == "float":
            ok = v.t == "float" and fconst(v.v)
        elif x.kind == "str":
            ok = v.t == "str" and v.v.startswith("@s.")
        elif x.kind == "bytes":
            ok = v.t == "bytes" and v.v.startswith("@b.")
        elif x.kind == "True" or x.kind == "False":
            ok = v.t == "bool" and (v.v == "true" or v.v == "false")
        else:
            ok = x.kind == "None" and v.t == "None" and v.v == "null"
        if not ok:
            return Val("", "")
        items.append(Val(v.v, v.t))
        keys.append(f"{'tuple' if x.kind == 'tuple' else v.t} {v.v}")
    key = ("" if len(vals) == 0 else str(n.line // LINES)) + "(" + ", ".join(keys) + ")"
    if key not in self.tconsts:
        d = Data("tuple", f"@tc.{len(self.tconsts)}")
        d.text = self.ctype("tuple", [v.t for v in items])  # (its type: union_proof reads it where a machine address reads the tuple)
        d.items = items
        # Constant item boxes belong to the defining module, even when a
        # later imported read converts this tuple in another module.
        if self.idhere():
            for original in items:
                constant = Val(original.v, original.t)
                constant.lit = True
                d.refs.append(self.dyn_id_box(constant).v if constant.t == "float" or (constant.t == "int" and (int(constant.v) < -5 or int(constant.v) > 256)) else "")
        self.consts.append(d)
        self.tconsts[key] = d.name
        self.tconstdata[d.name] = d
    return Val(self.tconsts[key], self.ctype("tuple", [v.t for v in vals]))

def gen_stack_tuple(self, vals: list[Val]) -> Val:
    # tuple_, in this function's frame (a slot of its items, lowered to an array): the *args of
    # a call of a function that copies them to the heap before it could keep them (stack_ok),
    # made outside a coroutine, whose slots need not be on the stack where pys_on_stack looks
    t = self.ctype("tuple", [v.t for v in vals])
    self.n += 1
    i = Ins("slot", t, "")
    i.k = 2
    i.r = one_num(self.n)
    self.slot(i)
    p = f"%stk.{self.n}"
    ts = targs(t)
    for j in range(len(vals)):
        self.tput(Val(p, t), j, vals[j], ts)
    return Val(p, t)

def gen_stack_ok(self, f: FnInfo) -> bool:
    # whether a call of f may make f's *args tuple in its own frame (stack_tuple), where it is
    # gone once f returns: f copies the tuple to the heap before any statement that could
    # keep it (keep_stack), and it keeps it nowhere else (stack_kept). A dict probe with the
    # key, the most a cache's hit does with its arguments (lib/functools), then allocates
    # nothing
    if f.stk < 0:
        f.stk = 0
        if f.vararg >= 0 and f.node.kind == "def" and not f.export and not f.pyexport:
            names: dict[str, bool] = {f.params[f.vararg]: True}
            body = f.node.kids[2].kids
            added = True
            while added:
                added = False
                for st in body:
                    if stack_aliases(st, names):
                        added = True
            ns = list(names)
            if len([st for st in body if stack_kept(st, ns)]) == 0:
                f.stk = 1
                f.stknames = names
    return f.stk == 1

def gen_stack_key(self, t: str, ms: list[str]) -> bool:
    # whether o[k] of an object of class t, which calls its methods ms with k (__getitem__,
    # __setitem__, or both for o[k] op= v), may make a tuple display k in its own frame, where it
    # is gone once they return: every method that it may call (a subclass's override too) only
    # reads the key (key_read), so no copy is needed
    ci = self.classes[t]
    cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, t)] if ci.tag > 0 else [ci]
    for c in cs:
        for m in ms:
            if m not in c.methods or not self.key_read(c.methods[m]):
                return False
    return True

def gen_key_read(self, f: FnInfo) -> bool:
    # whether f, a method that o[k] calls with k, takes a tuple k as it is (stack_keyed) and only
    # reads it, its items, its length or its type, and the locals assigned it (key_reads): it can
    # keep none of them, nor return it, nor let a closure, a generator expression or a generator's
    # frame hold it (stack_kept)
    if f.keyread < 0:
        f.keyread = 0
        if stack_keyed(f) and f.node.kind == "def" and not f.export and not f.pyexport:
            names: dict[str, bool] = {f.params[1]: True}
            body = f.node.kids[2].kids
            added = True
            while added:
                added = False
                for st in body:
                    if stack_aliases(st, names):
                        added = True
            bound: dict[str, bool] = {}
            local_names(body, bound)
            for st in body:
                comp_vars(st, bound)  # (len in [len(k) for len in fs] is not the builtin)
            builtins: dict[str, bool] = {}
            for b in ["len", "isinstance", "int", "float", "str", "bool"]:
                if b not in bound and b not in f.params and b not in self.funcs and b not in self.classes and b not in self.mvars:
                    builtins[b] = True  # (another module's own len is named m$len where it calls it)
            key = f.params[1] if f.params[1] not in bound else ""
            ns = list(names)
            if len([st for st in body if stack_kept(st, ns) or not key_reads(st, names, builtins, key)]) == 0:
                f.keyread = 1
    return f.keyread == 1

def gen_keep_stack(self, n: Node) -> None:
    # before statement n of a function whose *args tuple may be in its caller's frame
    # (stack_ok): each local that may hold the tuple and that n uses other than to look it up
    # or read its items (stack_uses) holds its heap copy from here on, which the first such
    # statement of a call makes. A tuple that is not in a frame (runtime.c's pys_on_stack), as
    # a call through a Callable passes it, is kept as it is
    ns = self.curfn.stknames
    k = n.kind
    if k == "assign" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[1].kind == "name" and n.kids[1].s in ns:
        return  # (y = args: y may hold the tuple too, see stack_aliases)
    out: dict[str, bool] = {}
    if (k == "if" or k == "assert") and n.kids[0].kind == "name" and n.kids[0].s in ns:
        for c in n.kids[1:] if k == "assert" else []:
            self.stack_uses(c, out)  # (if args: whether it has items)
    elif k == "if":
        self.stack_uses(n.kids[0], out)
    elif k == "match":
        for c in n.kids:
            if c.kind != "block":
                self.stack_uses(c, out)  # (its subject, and its cases' guards)
    elif k == "for":
        self.stack_target(n.kids[0], out)
        if n.kids[1].kind != "name" or n.kids[1].s not in ns:
            self.stack_uses(n.kids[1], out)  # (for x in args reads its items)
    elif k == "with":
        for w in n.kids[:-1]:
            self.stack_uses(w.kids[0], out)
            if len(w.kids) > 1:
                self.stack_target(w.kids[1], out)
    elif k == "assign" or k == "annassign" or k == "augassign":
        ts = n.kids[:-1] if k == "assign" else [n.kids[0]]
        for x in ts:
            self.stack_target(x, out)
        if k != "annassign" or len(n.kids) == 3:
            self.stack_uses(n.kids[-1], out)
    elif k == "expr" or k == "return" or k == "raise" or k == "assert" or k == "del":
        for c in n.kids:
            self.stack_uses(c, out)
    for nm in out:
        t = unopt(self.ltype.get(nm, ""))
        if nm not in self.lreg or nm in self.compvars or not is_tuple(t):
            continue  # (not assigned yet here: it holds nothing; or a comprehension's own)
        if ".stk" not in self.lreg:
            self.alloca(t, ".stk")  # (the heap copy, once made)
        hs = self.lreg[".stk"]
        v = self.mload('%ptr', self.lreg[nm])
        h = self.mload('%ptr', hs)
        lchk = self.label()
        lcopy = self.label()
        lnew = self.label()
        lold = self.label()
        ldone = self.label()
        self.cbr(self.scalar_cmp('eq', Val(v, '%ptr'), Val(h, '%ptr')), ldone, lchk)  # (it holds the copy: a statement before kept it)
        self.place(lchk)
        self.cbr(self.num_cmp('!=', Val(self.rt('pys_on_stack', 'i64', [f'ptr {v}']), "int"), Val('0', "int")).v, lcopy, ldone)
        self.place(lcopy)
        self.cbr(self.scalar_cmp('eq', Val(h, '%ptr'), Val('null', '%ptr')), lnew, lold)
        self.place(lold)
        self.mstore('%ptr', h, self.lreg[nm])  # (the copy another local's statement made)
        self.br(ldone)
        self.place(lnew)
        cp = self.alloc_fixed(t).v
        for j in range(tslots(t)):  # (each slot: a promoting int item's Mpz word too, hislot)
            wd = self.mload('int', self.maddr('int', f'{v}', f'{j}'))
            self.mstore('int', wd, self.maddr('int', f'{cp}', f'{j}'))
        self.mstore('%ptr', cp, hs)
        self.mstore('%ptr', cp, self.lreg[nm])
        self.br(ldone)
        self.place(ldone)

def gen_stack_target(self, t: Node, out: dict[str, bool]) -> None:
    # stack_uses of an assignment's target: d[x] = v stores the key x
    if t.kind == "index" and len(t.kids) == 2 and t.kids[1].kind == "name" and t.kids[1].s in self.curfn.stknames:
        out[t.kids[1].s] = True
        self.stack_uses(t.kids[0], out)
    elif t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        for c in t.kids:
            self.stack_target(c, out)
    elif t.kind == "attr":
        self.stack_uses(t.kids[0], out)
    elif t.kind != "name":
        self.stack_uses(t, out)

def gen_stack_uses(self, n: Node, out: dict[str, bool]) -> None:
    # the names of curfn.stknames that expression n uses other than as a key it looks up (x in
    # d, x in xs, d[x], d.get(x)) or as a tuple whose items it reads (f(*x), len(x), x[i]): the
    # uses that could keep what the name holds
    ns = self.curfn.stknames
    k = n.kind
    if k == "name":
        if n.s in ns:
            out[n.s] = True
        return
    if len(n.kids) > 0:
        a = n.kids[0]
        if k == "cmp" and len(n.kids) == 2 and (n.s == "in" or n.s == "not in") and a.kind == "name" and a.s in ns:
            t = unopt(self.probe_type(n.kids[1]))
            if is_dict(t) or is_set(t) or is_list(t) or is_tuple(t):
                self.stack_uses(n.kids[1], out)
                return
        if k == "cmp" and len(n.kids) == 2 and (n.s == "in" or n.s == "not in") and n.kids[1].kind == "name" and n.kids[1].s in ns:
            self.stack_uses(a, out)  # (x in args: its items)
            return
        if k == "unary" and n.s == "not" and a.kind == "name" and a.s in ns:
            return
        if k == "index" and len(n.kids) == 2 and n.kids[1].kind == "name" and n.kids[1].s in ns and is_dict(unopt(self.probe_type(a))):
            self.stack_uses(a, out)
            return
        if k == "index" and len(n.kids) == 2 and a.kind == "name" and a.s in ns:
            self.stack_uses(n.kids[1], out)
            return
        if k == "call" and len(n.kids) >= 2 and a.kind == "attr" and a.s == "get" and n.kids[1].kind == "name" and n.kids[1].s in ns and is_dict(unopt(self.probe_type(a.kids[0]))):
            self.stack_uses(a.kids[0], out)
            for c in n.kids[2:]:
                self.stack_uses(c, out)
            return
        if k == "call" and len(n.kids) == 2 and a.kind == "name" and a.s == "len" and not self.bound("len") and n.kids[1].kind == "name" and n.kids[1].s in ns:
            return
        if k == "starred" and a.kind == "name" and a.s in ns:
            return
    for c in n.kids:
        self.stack_uses(c, out)

def gen_lookup_key(self, n: Node) -> bool:
    # whether n is a tuple display that a lookup takes as its key, which it keeps nowhere: it
    # can be made in the frame (stack_tuple) instead of on the heap
    return n.kind == "tuple" and len(n.kids) > 0 and len([x for x in n.kids if x.kind == "starred"]) == 0

def gen_probe_type(self, n: Node) -> str:
    # the static type of n where it is a variable (static_type, or a global that may not be
    # assigned yet, whose read then raises first) or a field of one (self.d), or ""
    if n.kind == "attr" and len(n.kids) == 1:
        o = unopt(self.probe_type(n.kids[0]))
        return self.classes[o].ftypes.get(n.s, "") if o in self.classes else ""
    t = self.static_type(n)
    if t == "" and n.kind == "name" and n.s not in self.ltype and n.s not in self.compvars and not self.unbound_local(n.s):
        return self.gtypes.get(n.s, "")
    return t

def gen_tget(self, v: Val, i: int) -> Val:
    item = Ins("tuple.load", "*" + packed_item(targs(v.t)[i]), targs(v.t)[i])
    item.k = i
    item.a = [v]
    self.put(item, 2)
    value = self.big_item(v, self.from_slot(tmpname(item.r[1]), "int"), hislot(v.t, i), "") if item.s == BIG else self.from_slot(tmpname(item.r[1]), item.s)
    if self.idhere() and v.v in self.tconstdata and item.s in ["int", "float", BIG]:
        # A literal fixed tuple still names the module's scalar constants. Its
        # conversion into runtime-length storage must not manufacture new items.
        original = self.tconstdata[v.v].items[i]
        literal = Val(original.v, original.t)
        literal.lit = True
        boxes = self.tconstdata[v.v].refs
        value.idfrom = boxes[i] if i < len(boxes) and boxes[i] != "" else self.dyn_id_box(literal).v
    return value

def gen_tslot(self, v: Val, k: int) -> Val:
    # slot k of tuple v, past its items: a promoting int item's Mpz word, which no type describes,
    # read as an int by a bits cast (tslots)
    w = Ins("tuple.load", "%slot", BIG)
    w.k = k
    w.a = [v]
    self.put(w, 2)
    return self.cast(Val(tmpname(w.r[1]), "%slot"), "int", "bits")

def gen_tstore(self, v: Val, index: int, slot: str, ts: list[str]) -> None:
    # slot index of tuple v (an item's, or past them a promoting int item's Mpz word: tslots)
    item = Ins("tuple.store", "", ts[index] if index < len(ts) else BIG)
    item.k = index
    item.a = [v, Val(slot, "*" + packed_item(ts[index]) if index < len(ts) else "%slot")]
    self.put(item, 1)

def gen_tput(self, v: Val, index: int, x: Val, ts: list[str]) -> None:
    # x, a value of the type of item index of tuple v, into its slots: a promoting int's value, or
    # TSLOT_BIG and its Mpz word (bigints.py)
    if ts[index] == BIG:
        b = self.to_big(x)
        w = Val(self.scalar_cast("ptrtoint", self.big_hi(b), "int"), "int")
        self.tstore(v, index, self.select(self.scalar_cmp("ne", w, Val("0", "int")), Val(TSLOT_BIG, "int"), self.big_lo(b)), ts)
        self.tstore(v, hislot(v.t, index), w.v, ts)
        return
    self.tstore(v, index, self.to_slot(x, BIG in ts[index]), ts)  # (a tuple of promoting ints, as its type's item: kept)

def gen_usub_items(self, t: str) -> list[str]:
    # the item types of closed union t's members that an index selects from: a list's, a
    # dict's values' and a str's (its characters)
    items: list[str] = []
    for m in umembers(t):
        if is_list(m):
            items.append(elem(m))
        elif is_dict(m):
            items.append(targs(m)[1])
        elif m == "str":
            items.append("str")
    return items

def gen_unone(self, o: Val, msg: str, kind: str = "TypeError") -> Val:
    # closed union value o, which raises msg (a TypeError, or kind) where it is None, as the union it holds.
    # A branch tests it, as utest's does, not a check: nullcheck removes a check that an equal
    # value's test dominates, and the tag's read then has no test of its own box to prove it.
    if not is_opt(o.t):
        return o
    bad = self.label()
    arm = self.label()
    self.cbr(self.ptr_cmp('==', o, Val('null', 'None')).v, bad, arm)
    self.place(bad)
    self.raise_(kind, self.sconst(msg))
    self.place(arm)
    return Val(o.v, unopt(o.t)).identity(o)

def gen_usubscript(self, n: Node, o: Val) -> Val:
    # o[k] for a closed union o of builtin values (numbers, strs, lists and dicts, as a
    # recursive alias's value is, which may be None): k is evaluated once, then the member that
    # the box's tag names is indexed as a value of its own type is. A member whose type takes no
    # such index raises CPython's TypeError there, and a dict whose keys are of another type its
    # KeyError: the errors CPython raises for that object. The result is one of the members'
    # items, which a recursive alias's own type holds (doc["rows"][0]["id"] needs no narrowing).
    t = unopt(o.t)
    index = self.expr(n.kids[1], "")
    kt = index.t
    if kt not in ["int", "bool", "str", BIG]:
        self.err(f"indexing a closed union value ({typestr(o.t)}) with {typestr(kt)} is not supported: narrow the value with isinstance() first, or index it with an int or a str")
    rt = self.union_type(self.usub_items(t))
    if rt.startswith("!"):
        self.err(f"indexing a closed union value ({typestr(o.t)}) is not supported ({rt[1:]}): narrow it with isinstance() first")
    o = self.unone(o, "'NoneType' object is not subscriptable")
    end = self.label()
    ph = Ins("phi", rt, "")
    tag = self.mload('int', o.v)
    members = umembers(t)
    for i in range(len(members)):
        m = members[i]
        nxt = self.label() if i + 1 < len(members) else ""
        if nxt != "":
            arm = self.label()
            self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(self.utag(m)), "int")).v, arm, nxt)
            self.place(arm)
        bad = comparison_invalid("[]", m, kt)
        if bad == "" and not (is_list(m) or is_dict(m) or m == "str"):
            bad = f"'{tname(m)}' object is not subscriptable"
        if bad != "":
            self.raise_("TypeError", self.sconst(bad))
        elif is_dict(m) and (targs(m)[0] == "str") != (kt == "str"):
            self.key_error(index)  # (no key of that type)
        else:
            item = self.uget(Val(o.v, t), m)
            # (a sequence's index as an int: a bool's, or a promoting int's, bigints.py)
            at = self.as_int(index) if kt == "bool" or (kt == BIG and not is_dict(m)) else index
            r = self.subscript(mk("index", "", n.line, [self.vnode(item), self.vnode(at)]), item)
            self.incoming(ph, self.coerce(r, rt).v, self.cur)
            self.br(end)
        if nxt != "":
            self.place(nxt)
    self.place(end)
    return Val(self.phi(ph), rt)

def gen_indexed_ord(self, n: Node) -> Val | None:
    # Code point of an indexed str. Runtime mode indexes bytes, and comparison
    # methods have their own error path for invalid indexing.
    source, index = n.kids
    if self.rtmode or self.curfn.cmpops or self.static_type(source) != "str":
        return None
    text = self.expr(source, "")  # the index may rebind the string
    position = self.seq_index(index, "TypeError: string indices must be integers, not 'NoneType'")
    return Val(self.rt("pys_text_ord_at", "i64", [f"ptr {text.v}", f"i64 {position.v}"]), "int")

def gen_index(self, n: Node, want: str = "") -> Val:
    c = n.kids[0]
    if c.kind == "attr" and n.kids[1].kind != "slice" and self.dotted(c) == "os.environ":
        # os.environ[name]: the variable's value, or KeyError (the mapping itself is no value)
        name = self.coerce(self.expr(n.kids[1], "str"), "str", "the name in os.environ[...]")
        return Val(self.rt("pys_environ_get", "ptr", [f"ptr {name.v}"]), "str")
    if c.kind == "name" and c.s not in self.ltype and self.galias_class(c.s):
        self.err(GALIASSUB.replace("NAME", short(c.s)))
    f = c.kids[0] if c.kind == "call" else c
    if c.kind == "call" and n.kids[1].kind == "int" and n.kids[1].s == "0" and f.kind == "attr" and f.s == "split" and len(c.kids) <= 3 and plain_args(c.kids[1:]) and self.dotted(f) == "" and (f.kids[0].kind != "name" or self.static_type(f.kids[0]) == "str") and not is_super(f.kids[0]):
        # s.split()[0], s.split(sep)[0], s.split(sep, n)[0]: the first part alone, made without
        # the list or the other parts (pys_str_split_first). The receiver is evaluated as call()
        # evaluates it, and what is not a str's split is indexed as it was
        self.line = c.line
        o = self.expr(f.kids[0], self.default_want(f.kids[0], f.s, c.kids[1:], ""))
        if o.t == "str":
            return self.bmethod(o, f.s, c.kids[1:], True)
        r = self.method(o, f.s, c.kids[1:])
        self.close_temp(f.kids[0], o)
        return self.subscript(n, r)
    return self.subscript(n, self.expr(c, ""), want)

def gen_subscript(self, n: Node, o: Val, want: str = "") -> Val:
    # o[i], where o is the value of n.kids[0] and n.kids[1] the index
    o = bborrow(self, o, BITEM)
    if self.curfn.cmpops:
        if self.term and o.v == "undef":
            return Val("undef", "int")
        # Evaluate a key exactly once before a definite builtin indexing error.
        # Custom objects and optional receivers retain their ordinary dispatch.
        if n.kids[1].kind != "slice" and (o.t in ["None", "bool", "int", "float", "str", "bytes"] or is_list(o.t) or is_dict(o.t) or is_tuple(o.t) or is_vtuple(o.t) or is_set(o.t)):
            index = self.expr(n.kids[1], "")
            if self.term and index.v == "undef":
                return Val("undef", "int")
            error = comparison_invalid("[]", o.t, index.t)
            if error != "" and o.infer_from == "" and index.infer_from == "":
                self.raise_("TypeError", self.sconst(error))
                return Val("undef", "int")
            n = mk("index", "", n.line, [self.vnode(o), self.vnode(index)])
    if self.bkind(o.t) == "dict" and "__missing__" in self.classes[o.t].methods and "__getitem__" not in self.classes[o.t].methods:
        return self.bmissing(o, n.kids[1])  # (dict's lookup, then __missing__: builtin_bases.py)
    if self.bdecays(o.t, BITEM):
        o = self.bview(o)  # (o[i] of a class deriving from a builtin container, as the container's: builtin_bases.py)
    t = unopt(o.t)
    sub = "TypeError: 'NoneType' object is not subscriptable"  # (once the index is evaluated)
    if t == "dyn":
        return self.dyn_getitem(o, self.expr(n.kids[1], "dyn"))  # (its box's type's: dynamic.py)
    if self.value_union(t) and n.kids[1].kind != "slice" and len(self.usub_items(t)) > 0:
        return self.usubscript(n, o)  # (the member its tag names: below)
    if t in ["fn[b:list]", "fn[b:dict]", "fn[b:tuple]", "fn[b:set]", "fn[b:frozenset]"]:
        self.err(f"{t[5:-1]}[...] as a value is not supported (only annotations may name a type: a type alias is a module-level name = {t[5:-1]}[...] that nothing else binds)")
    if is_kw(t) and n.kids[1].kind == "str":
        # kwargs["name"]: the keyword argument name, or CPython's KeyError where the call passed none
        names = kw_names(t)
        if n.kids[1].s in names:
            return self.tget(self.kw_tuple(o), names.index(n.kids[1].s))
        self.raise_("KeyError", self.repr(Val(self.sconst(n.kids[1].s), "str")).v, self.sconst("KeyError"))
        self.place(self.label())  # (not reached)
        return Val("null", "None")
    if is_kw(t) and (len(kw_types(t)) == 0 or len([x for x in kw_types(t) if x != kw_types(t)[0]]) > 0):
        # kwargs[k] of values of different types (or none): the value of the name k is, of
        # their union, or CPython's KeyError
        k = self.expr(n.kids[1], "str")
        o = self.unwrap(o, sub)
        if k.t != "str":
            self.err(f"a {typestr(k.t)} key of a {typestr(t)} is not supported: its keys are str")
        return self.pick(self.kw_tuple(o), [self.cmp2("==", k, Val(self.sconst(x), "str")) for x in kw_names(t)], "KeyError", self.repr(k).v, f"indexing a {typestr(t)} with a variable key", want)
    if is_kw(t):
        o = self.kw_dict(o)  # (another key: looked up in the dict CPython makes)
        t = o.t
    if is_vtuple(t):
        i = self.seq_index(n.kids[1], "TypeError: tuple indices must be integers or slices, not NoneType", o, sub)
        o = self.unwrap(o, sub)
        return self.vtuple_item(o, i)
    if t == "bytes":
        i = self.seq_index(n.kids[1], "TypeError: byte indices must be integers or slices, not NoneType", o, sub)
        o = self.unwrap(o, sub)
        return self.bytes_read(o, i)
    if is_list(t) or t == "str":
        i = self.seq_index(n.kids[1], "TypeError: list indices must be integers or slices, not NoneType" if is_list(t) else "TypeError: string indices must be integers, not 'NoneType'", o, sub)
        o = self.unwrap(o, sub)
        if t == "str":
            return Val(self.rt("pys_str_get", "ptr", [f"ptr {o.v}", f"i64 {i.v}"]), "str")
        return self.list_read(o, i)
    if is_dict(t):
        kv = targs(t)
        if self.lookup_key(n.kids[1]):
            self.stkkey = n.kids[1]  # (memo[(i, j)])
        kval = self.expr(n.kids[1], kv[0])
        self.stkkey = self.nokey
        if kv[0] == "int" and kval.t == "dyn":
            o = self.unwrap(o, sub)
            return self.dict_value(o, self.int_key_entry(o, kval, True))
        if kv[0] == "dyn" and kval.t == "int":
            return self.from_slot(self.int_any_lookup(self.unwrap(o, sub), kval, True), kv[1])
        if (kval.t == BIG or kval.t == BIGOPT) and self.dict_bigkey(t):
            o = self.unwrap(o, sub)
            return self.dict_value(o, self.big_key_entry(o, self.big_key(kval), "pys_dict_big_entry"))  # (a key past 64 bits: bigints.py)
        kx = self.dkey(kval, kv[0])
        o = self.unwrap(o, sub)
        if bool_for_int(kval.t, kv[0]):
            key = self.to_slot(kx)
            if self.dict_int(t):
                return self.big_dict_value(o, self.bool_find(o.v, kval, key))  # (an int past 64 bits: bigints.py)
            return self.held_value(self.from_slot(self.rt("pys_dict_val", "i64", [f"ptr {o.v}", f"i64 {self.bool_find(o.v, kval, key)}"]), kv[1]))
        if self.dict_int(t):
            return self.big_dict_value(o, self.nonekey(kx, "", "pys_dict_entry", [f"ptr {o.v}", f"i64 {self.to_slot(kx)}"], self.key_fx(kv[0]), kv[0]))
        return self.held_value(self.from_slot(self.nonekey(kx, "", "pys_dict_getitem", [f"ptr {o.v}", f"i64 {self.to_slot(kx)}"], self.key_fx(kv[0]), kv[0]), kv[1]))  # (a tuple of ints: bigints.held)
    if is_tuple(t) or t in self.nts:
        ts = targs(t) if is_tuple(t) else self.classes[t].fields  # (a NamedTuple's fields)
        c = self.const_of(n.kids[1], {}, True) if self.lit_context() else None
        i = self.expr(c if c is not None and c.kind in ["int", "unary", "True", "False"] else n.kids[1], "int")
        if i.t == "bool" and (i.v == "true" or i.v == "false"):
            i = Val("1" if i.v == "true" else "0", "int")
        if is_tuple(t) and (i.t == "int" or i.t == "bool" or i.t == BIG) and i.v.startswith("%"):
            # t[i] of a variable i: the item there, of the items' type or their union, or
            # CPython's IndexError past either end
            o = self.unwrap(o, sub)
            at = self.as_int(self.big_index(i, i))  # (past 64 bits, CPython's IndexError: bigints.py)
            at = Val(self.select(self.num_cmp('<', at, Val('0', "int")).v, Val(self.scalar('add', [at, Val(str(len(ts)), "int")]), "int"), at), "int")
            msg = Val(self.sconst("tuple index out of range"), "str").v
            return self.pick(o, [self.num_cmp('==', at, Val(str(x), "int")) for x in range(len(ts))], "IndexError", msg, f"indexing a {typestr(t)} with a variable index", want)
        if i.t != "int" or i.v.startswith("%"):
            self.err("tuple index must be an integer constant")
        j = int(i.v)
        if j < 0:
            j += len(ts)
        if j < 0 or j >= len(ts):
            # (rather than CPython's IndexError where it runs: the item would have no type)
            self.err(f"tuple index out of range: {i.v} for a tuple of {len(ts)} item{'s' if len(ts) != 1 else ''} (a constant index is checked at compile time)")
        if t in self.nts:
            self.notnone(o, sub)
            return self.getfield(o, self.field(o, ts[j]), ts[j])
        return self.tget(self.unwrap(o, sub), j)
    if t in self.classes:
        # o[k]: o.__getitem__(k), once k is evaluated; a tuple display k in the frame where
        # __getitem__ only reads it (o[i, j]: stack_key)
        keyt = self.argtype(t, "__getitem__", 1, f"'{tname(t)}' object is not subscriptable")
        if self.lookup_key(n.kids[1]) and self.stack_key(t, ["__getitem__"]):
            self.stkkey = n.kids[1]
        ik = self.expr(n.kids[1], keyt)
        self.stkkey = self.nokey
        self.notnone(o, sub)
        if t == BYTEARRAYC:
            ik = self.big_index(ik, ik)  # (a bytearray's, as CPython's: bigints.py)
        return self.protocol(o, "__getitem__", [ik])
    self.err(f"'{tname(t) if is_gen(t) else t}' object is not subscriptable")
    return o

def gen_pick(self, o: Val, tests: list[Val], exc: str, msg: str, what: str, want: str, dflt: Val | None = None) -> Val:
    # item k of tuple o where tests[k] (computed already) holds, the first that does, as the
    # type of o's items (and dflt) or their union; where none does, dflt, or else raise
    # exc(msg). Of no items, the raise, and a value of the type the context expects (which no
    # return statement then sees)
    ts = targs(o.t) + ([dflt.t] if dflt is not None else [])
    if len(ts) == 0:
        self.raise_(exc, msg)
        self.place(self.label())  # (not reached)
        t = want if want != "" and "?" not in want else "None"
        return Val("0" if t == "int" else fbits("0.0") if t == "float" else "false" if t == "bool" else "null", t)
    rt = ts[0] if len([x for x in ts if x != ts[0]]) == 0 else BIG if all(x == "int" or x == BIG for x in ts) else self.union_type(ts)
    if rt.startswith("!"):
        self.err(f"{what} is not supported: {rt[1:]}")
    ph = Ins("phi", rt, "")
    end = self.label()
    for k in range(len(tests)):
        arm = self.label()
        nxt = self.label()
        self.cbr(tests[k].v, arm, nxt)
        self.place(arm)
        v = self.coerce(self.tget(o, k), rt)
        self.incoming(ph, v.v, self.cur)
        self.br(end)
        self.place(nxt)
    if dflt is not None:
        v = self.coerce(dflt, rt)
        self.incoming(ph, v.v, self.cur)
        self.br(end)
    else:
        self.raise_(exc, msg)
    self.place(end)
    return Val(self.phi(ph), rt)

def gen_list_read(self, o: Val, i: Val) -> Val:
    # Both operands have run, and o is not None. Check the current length: unsigned
    # comparison also sends every negative index to the runtime's normalization and errors.
    # No call or allocation separates this check from the existing inline list.load.
    if self.list_id_kind(o.t) != 0 and not self.fn.build.scalar_reads:
        return self.list_item(o, i)
    if o.t != "list[int]" or "listfast" not in self.opts:
        return self.list_value(o, i.v, self.list_get("list.get", [o, i]))
    fast = self.label()
    slow = self.label()
    done = self.label()
    length = self.list_len(o)
    self.cbr(self.int_ucmp('<', Val(i.v, "int"), Val(length, "int")).v, fast, slow)
    ph = Ins("phi", "*int", "")
    self.place(fast)
    read = Ins("list.load", "*int", "")
    read.a = [o, i]
    self.put(read, 4)
    self.incoming(ph, tmpname(read.r[0]), self.cur)
    self.br(done)
    self.place(slow)
    v = self.list_get("list.get", [o, i])
    self.incoming(ph, v, self.cur)
    self.br(done)
    self.place(done)
    return self.list_value(o, i.v, self.phi(ph))

def gen_bytes_read(self, o: Val, i: Val) -> Val:
    # b[i] of a bytes o (not None): as list_read, an index below the length (an unsigned
    # comparison, which sends a negative one to the runtime) reads its byte inline. A bytes
    # never changes in place, so nothing between the check and the load can shorten it
    if "listfast" not in self.opts:
        return Val(self.rt("pys_bytes_get", "i64", [f"ptr {o.v}", f"i64 {i.v}"]), "int")
    fast = self.label()
    slow = self.label()
    done = self.label()
    self.cbr(self.int_ucmp('<', Val(i.v, "int"), Val(self.mload('int', o.v), "int")).v, fast, slow)
    ph = Ins("phi", "int", "")
    self.place(fast)
    p = self.maddr('%byte', o.v, self.scalar('add', [Val(i.v, 'int'), Val(str(STR_HEADER_SIZE), 'int')]))
    self.incoming(ph, self.scalar_cast('zext', Val(self.mload('%byte', p), '%byte'), 'int'), self.cur)
    self.br(done)
    self.place(slow)
    v = self.rt("pys_bytes_get", "i64", [f"ptr {o.v}", f"i64 {i.v}"])
    self.incoming(ph, v, self.cur)
    self.br(done)
    self.place(done)
    return Val(self.phi(ph), "int")

def gen_argtype(self, t: str, m: str, j: int, missing: str) -> str:
    # the type of parameter j of the special method m of class t, which an operator calls (its
    # argument is evaluated for that type); missing: the error where t does not define m
    ms = self.classes[t].methods
    if m not in ms:
        self.err(missing)
    if ms[m].bad != "":
        self.err(ms[m].bad)  # (an imported module's method that cannot be compiled)
    return ms[m].ptypes[j] if j < len(ms[m].ptypes) else ""

def gen_slice_written(self, bounds: list[Node]) -> list[Val]:
    # the bounds of a slice as they are written, for a class of lib's that takes them so (a
    # bytearray's _getslice, _setslice and _delslice): start, stop and step, each an int (a bool
    # or a promoting int as one), an int | None, or None where it is left out
    vs: list[Val] = []
    for bx in bounds + [mk("omit", "", self.line, [])] * (3 - len(bounds)):
        bv = self.expr(bx, "int") if bx.kind != "omit" else Val("null", "None")
        if bv.t == "bool" or bv.t == BIG:
            bv = self.as_int(bv)  # (a promoting int is narrowed: past 64 bits, OverflowError)
        elif bv.t == BIGOPT:
            bv = self.big_opt_narrow(bv)  # (an int | None of a module that opts in, narrowed so too)
        if bv.t != "int" and bv.t != "None" and unopt(bv.t) != "int":
            self.err("slice indices must be integers or None or have an __index__ method")
        vs.append(bv)
    return vs

def gen_protocol(self, o: Val, m: str, args: list[Val]) -> Val:
    # the call of the special method m of o's class that an operator makes (o[k] calls
    # __getitem__), with the arguments it has evaluated; o is known not to be None
    f = self.classes[o.t].methods[m]
    if f.npos < len(args) + 1:
        self.err(f"{m} must take {len(args)} argument{'s' if len(args) != 1 else ''} besides self")
    return self.call_fn(f, [o] + args, [])

def gen_obj_iter(self, v: Val, none: str, missing: str, name: str = "__iter__") -> Val:
    # what iterating over object v gives at once (list(), sorted(), str.join(), ...): the list
    # its __iter__ (or __reversed__) returns the iterator of (see iter_ret), or a new list of the
    # items its iterator object's __next__ gives (obj_iterator)
    it = self.obj_iterator(v, none, missing, name)
    return it if is_list(it.t) or is_gen(it.t) else self.drain(it)

def gen_obj_iterator(self, v: Val, none: str, missing: str, name: str = "__iter__") -> Val:
    # iter(v) of object v: the list its __iter__ returns the iterator of (see iter_ret), or the
    # iterator object __iter__ returns, an object of a class with __next__ (is_iterator). With
    # name "__reversed__", reversed(v): only the list its __reversed__ returns the iterator of. v
    # None raises none ("Kind: text"); missing is the error where v's class does not define
    # __iter__ (CPython iterates by __getitem__ then, which is not supported)
    if self.bdecays(v.t, BITER if name == "__iter__" else BREV):
        # (an object of a class deriving from a builtin container, which leaves iteration to
        # it: the container itself, as its items are read where it stands: builtin_bases.py)
        return self.as_list(self.unwrap(self.bview(v), none), "iter") if not is_list(self.bbase(v.t)) else self.unwrap(self.bview(v), none)
    ms = self.classes[v.t].methods
    if name not in ms and "__getitem__" in ms:
        self.err(f"iterating over {short(v.t)} by its __getitem__ is not supported (CPython calls __getitem__(0), __getitem__(1), ... until IndexError): define __iter__")
    if name not in ms:
        self.err(missing)
    f = ms[name]
    if f.bad != "":
        self.err(f.bad)  # (an imported module's generator __iter__: its own error, not its type's)
    if f.gen:
        # (an __iter__ that yields: the generator its call makes)
        self.notnone(v, none)
        return self.protocol(v, name, [])
    if not f.iters and name == "__reversed__":
        # (CPython iterates over what it returns, which need not be an iterator)
        self.err(f"{short(v.t)}.__reversed__ returning {typestr(f.ret)} is not supported: return iter(xs) of a list xs of the items (-> Iterator[T])")
    self.notnone(v, none)
    it = self.protocol(v, name, [])
    if f.iters:
        return it
    if is_gen(it.t) and name == "__iter__":
        # (a generator that __iter__ returns, as itertools.chain(...) makes one, or one that it
        # holds: an iterator, as CPython's generators are; a loop over it does not own it)
        self.notnone(it, "TypeError: iter() returned non-iterator of type 'NoneType'")
        return it
    if not self.is_iterator(it.t):
        self.err(f"iter() returned non-iterator of type '{tname(it.t)}': {short(v.t)}.__iter__ must return an iterator, an object whose class defines __next__, or iter(xs) of a list xs (-> Iterator[T])")
    self.notnone(it, "TypeError: iter() returned non-iterator of type 'NoneType'")
    self.nn[it.v] = True
    return it

def gen_is_iterator(self, t: str) -> bool:
    # is t an iterator: a class (not a NamedTuple) whose __next__ gives the items
    return t in self.classes and t not in self.nts and "__next__" in self.classes[t].methods

def gen_next_type(self, t: str) -> str:
    # the type of the items of an object of class t: what its __next__ returns, or else its
    # __iter__'s iterator's (the list's items, see iter_ret); "" where that is not known
    seen: list[str] = []
    while t not in seen:
        seen.append(t)
        ms = self.classes[t].methods if t in self.classes and t not in self.nts else {}
        m = "__next__" if "__next__" in ms else "__iter__"
        if m not in ms or ms[m].bad != "":
            return ""
        r = self.instance(ms[m], [t], []).ret if ms[m].generic and ms[m].ret == "" else ms[m].ret
        if m == "__next__" or r == "":
            return r
        if ms[m].iters:
            return elem(r)
        t = r
    return ""  # a cycle of non-iterator __iter__ returns cannot supply an item type

def gen_iter_ret(self, e: Node) -> Val:
    # return iter(x) in an __iter__ that returns an Iterator[T]: the list[T] that iterator steps
    # through, as a for loop over x would: x for a list, a new list of the items of a tuple or
    # str, the list of an object's own __iter__; reversed(x), as iter(list(reversed(x))): a new
    # list of its items; an iterator other than these is not supported
    if e.kind == "call" and e.kids[0].kind == "name" and e.kids[0].s == "reversed" and not self.bound("reversed") and not self.bound("list") and len(e.kids) == 2 and e.kids[1].kind != "kw":
        e = mk("call", "", e.line, [mk("name", "iter", e.line, []), mk("call", "", e.line, [mk("name", "list", e.line, []), e])])
    if e.kind != "call" or e.kids[0].kind != "name" or e.kids[0].s != "iter" or self.bound("iter") or len(e.kids) != 2 or e.kids[1].kind == "kw":
        self.err(f"{short(self.curfn.cls)}.{self.curfn.name} must return iter(xs) or reversed(xs) here, where xs is a list, a tuple, a str or an object with __iter__")
    v = self.iterable(self.consume(e.kids[1], self.ret))
    if self.is_iterator(v.t):
        # (the iterator object of another object's __iter__, whose items its __next__ gives as
        # the loop asks for them: not a list of them)
        self.err(f"iter() of an object whose __iter__ returns a {short(v.t)} in {short(self.curfn.cls)}.__iter__ -> Iterator[T] is not supported: leave out the return annotation, or annotate -> {short(v.t)}")
    if (is_tuple(v.t) and v.t != "tuple[]") or v.t == RANGEC:
        v = self.as_list(v, "iter")  # (of the items, which share one type; a range's numbers)
    last = self.blk.code[-1] if len(self.blk.code) > 0 else Ins("", "", "")
    if last.op == "rt" and (last.s == "dict.keys" or last.s == "dict.values" or last.s == "dict.items" or last.s == "dict.big_items") and v.v == tmpname(last.r[0]):
        # (keys() is a list here; CPython's view iterator raises if the dict changes size; big_items:
        # the items() of tuples of promoting ints, bigints.big_items)
        self.err(f"iter() of a dict's {'items' if last.s == 'dict.big_items' else last.s[5:]}() in {self.curfn.name} is not supported: its iterator raises if the dict changes size; return iter(list(...)) of a copy")
    if v.t == "str":
        v = Val(self.rt("pys_str_list", "ptr", [f"ptr {v.v}"]), "list[str]")
    if v.t == "bytes":
        v = Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")
    if not is_list(v.t):
        self.err(f"iter() of {typestr(v.t)} in {self.curfn.name} is not supported: return iter(xs) of a list xs of the items")
    return v

def mark_free(n: Node, own: list[str]) -> None:
    # the reads in n of names that are not a generator expression's own variables (own): Node.free
    if n.kind == "name" and n.s not in own:
        n.free = True
    for k in n.kids:
        mark_free(k, own)


def gen_listcomp(self, n: Node, want: str, mode: str = "", into: str = "", arg: IterArg | None = None, kind: str = "list", resultsoft: bool = False) -> Val:
    self.path_void()  # (a loop: no attribute's fact outlasts its start, unions.py)
    # [e for t in it if c] runs as a loop appending to a fresh list (or to list into, of type
    # want, as xs.extend(e for ...) does item by item); t is scoped to it. mode any/all:
    # any(e for ...) / all(...) instead, stopping at the deciding element. kind "set": {e for
    # t in it if c}, adding to a fresh set (or to set into, as s.update(e for ...) does); kind
    # "discard": discarding each from set into, as s.difference_update(e for ...) does; kind
    # "dict": {k: v for ...} (e is the tuple of k and v), setting d[k] = v in a fresh dict.
    # Later for and if clauses are loops and tests nested in the first loop, in their order
    if async_genexp(n):
        # (an asynchronous generator expression that a consumer of items would take at once, as
        # list() or sum() takes a generator's: CPython's TypeError, an async generator being no
        # iterable; async for alone takes one: coroutines.agen_genexp)
        self.err("an asynchronous generator expression (an await in a generator expression) is no iterable, which CPython refuses with TypeError: 'async_generator' object is not iterable; make the list with an asynchronous list comprehension, [await ... for ...], or iterate it with async for")
    h = Ins("", "", "")
    if mode == "any" or mode == "all":
        res = self.alloca("bool", "")
        self.mstore('bool', 'false' if mode == 'any' else 'true', res)
    elif mode != "":
        res = ""  # (a reduction: mode is # and the key of its Reduce, which holds what it keeps)
    elif into != "":
        res = into
    else:
        h = self.hole(kind)
        res = tmpname(h.r[0])
    names: list[str] = []
    comp_names(n, names)
    if comp_unbound(n, names) != "":
        self.err(comp_unbound(n, names))
    if n.s == "gen":
        # (a generator expression's own scope, unlike a comprehension's (PEP 709): its element and
        # later clauses read the function's variables as free variables; its first iterable is
        # evaluated where the expression is, Node.free)
        for k in [n.kids[0]] + n.kids[3:]:
            mark_free(k, names)
    saved: list[str] = []
    held: list[int] = []
    boxes: list[str] = []
    for nm in names:
        saved.append(self.ltype.get(nm, "") + " " + self.lreg.get(nm, ""))
        held.append(self.compvars.get(nm, 0))
        boxes.append(self.idbox.get(nm, ""))
    app = mk("lcappend" if mode == "" else "reduce" if mode.startswith("#") else "anyall", mode[1:] if mode.startswith("#") else mode if mode != "" or kind == "list" else kind, n.line, [n.kids[0]])
    body = [app]
    for j in range(len(n.kids) - 1, 2, -1):
        # (a later for clause hides its own targets' names, but those it binds into an earlier
        # clause's variable; one that any() or all() decided in leaves the loop around it too:
        # see "compfor")
        c = n.kids[j]
        inner = mk("block", "", n.line, body)
        if c.kind == "compfor":
            shared: list[str] = []
            comp_shared(n, j, shared)
            # (an async for clause's loop is async, s: no any() or all() takes an asynchronous
            # comprehension, which is a generator expression there)
            body = [mk("compfor", "async" if c.s == "async" else mode if mode == "any" or mode == "all" else "", n.line, [c.kids[0], c.kids[1], inner, mk("names", " ".join(shared), n.line, [])])]
        else:
            body = [mk("if", "", n.line, [c.kids[0] if c.kind == "compif" else c, inner, mk("block", "", n.line, [])])]
    self.lcs.append(res)
    self.lct.append(elem(want) if is_list(want) and kind == "list" and "?" not in want else want if is_dict(want) and kind == "dict" and "?" not in want else selem(want) if is_set(want) and kind != "list" and kind != "dict" and "?" not in want else "")
    self.lcsoft.append(resultsoft)
    # (its variables are its own: the loop binds no outer local, but by :=. A copy: what the loop
    # learns of its variables goes to the dict it has, which is this one where it holds no fact)
    pre = dict(self.narrowed)
    share = self.compshare
    self.compshare = {}
    own: list[str] = []
    names_in(n.kids[1], own)
    # (a comprehension the program writes, not one the compiler makes of a call (made_var),
    # iterates iter() of its iterable's iterator, as CPython 3.13's does: see for_)
    written = not n.kids[1].made
    if n.kind == "asynccomp" and n.s == "async":
        self.async_for(mk("for", "async", n.line, [n.kids[1], n.kids[2], mk("block", "", n.line, body)]), own)  # (its first clause is async for: coroutines.py)
    else:
        self.for_(mk("for", "comp" if written else "", n.line, [n.kids[1], n.kids[2], mk("block", "", n.line, body)]), own, arg)
    self.narrowed = self.forget_walrus(pre, [n])
    self.compshare = share
    et = self.lct.pop()
    self.lcs.pop()
    self.lcsoft.pop()
    for i in range(len(names)):
        nm = names[i]
        sp = saved[i].find(" ")
        if sp == 0:
            if nm in self.ltype:
                del self.ltype[nm]
        else:
            self.ltype[nm] = saved[i][:sp]
            self.lreg[nm] = saved[i][sp + 1 :]
        if held[i] > 0:
            self.compvars[nm] = held[i]
        elif nm in self.compvars:
            del self.compvars[nm]
        if boxes[i] != "":
            self.idbox[nm] = boxes[i]
        else:
            self.idbox.pop(nm, "")
    if mode == "any" or mode == "all":
        return Val(self.mload('bool', res), "bool")
    if mode != "":
        return Val("", "")
    if et == "":
        self.err("cannot infer the element type of this comprehension")
    t = et if kind == "dict" else self.ctype("list" if kind == "list" else "set", [et])
    if into == "":
        self.decide_hole(h.k, t, False)
        if kind != "list":
            self.key_kind(targs(et)[0] if kind == "dict" else et, kind == "dict")  # (a tuple key's descriptor, a string constant, which lowering prints)
    return Val(res, t)

def gen_numeric_phi(self, result: Val, values: list[Val], edges: list[str]) -> Val:
    # Select provenance with the payload. Existing bindings retain their lazy slots;
    # a fresh arithmetic arm gets an empty slot, so selecting it does not allocate.
    if not self.idhere() or not numeric_identity(result.t) or not any(v.idfrom != "" or v.idslot != "" or (v.lit and (v.t == "float" or (v.t == "int" and (int(v.v) < -5 or int(v.v) > 256)))) for v in values):
        return result
    if all(v.idfrom != "" for v in values):
        identity = Ins("phi", "dyn", "")
        for j in range(len(values)):
            self.incoming(identity, values[j].idfrom, edges[j])
        result.idfrom = self.phi(identity)
        return result
    if len(values) == 2 and values[0].idslot != "" and values[0].idslot == values[1].idslot and values[0].idgen == values[1].idgen and self.idstores.get(values[0].idslot, 0) == values[0].idgen:
        # x = x if flag else x keeps the binding's slot without a selected pointer.
        result.identity(values[0])
        result.idheld = self.mem_load(Val(result.idslot, "&dyn")).v
        result.idversion = self.mem_load(Val(result.idcounter, "&int")).v if result.idcounter != "" else ""
        return result
    selected: list[Val] = []
    here = self.blk
    cur = self.cur
    term = self.term
    for j in range(len(values)):
        v = Val(values[j].v, values[j].t).identity(values[j])
        if v.idfrom == "" and v.idslot != "" and v.idcounter != "":
            selected.append(v)
            continue
        # Only scalar loads/stores and constant-box references are inserted before
        # the existing edge. No user operation or heap allocation is moved there.
        for block in self.fn.blocks:
            if block.label == edges[j]:
                self.blk = block
                self.cur = block.label
                self.term = False
                last = block.code.pop()
                box = v.idfrom if v.idfrom != "" else self.dyn_id_held(v).v if v.idslot != "" else self.dyn_id_box(values[j]).v if values[j].lit and (v.t == "float" or (v.t == "int" and (int(v.v) < -5 or int(v.v) > 256))) else "null"
                v.idslot = self.alloca("dyn", "")
                v.idheld = box
                v.idcounter = self.alloca("int", "")
                v.idversion = "0"
                self.mem_store(Val(v.idslot, "&dyn"), Val(box, "dyn"))
                self.mem_store(Val(v.idcounter, "&int"), Val("0", "int"))
                block.code.append(last)
                break
        selected.append(v)
    self.blk = here
    self.cur = cur
    self.term = term
    slot = Ins("phi", "&dyn", "")
    held = Ins("phi", "dyn", "")
    counter = Ins("phi", "&int", "")
    version = Ins("phi", "int", "")
    for j in range(len(selected)):
        self.incoming(slot, selected[j].idslot, edges[j])
        self.incoming(held, selected[j].idheld, edges[j])
        self.incoming(counter, selected[j].idcounter, edges[j])
        self.incoming(version, selected[j].idversion, edges[j])
    result.idslot = self.phi(slot)
    result.idheld = self.phi(held)
    result.idcounter = self.phi(counter)
    result.idversion = self.phi(version)
    result.idgen = -1  # a selected slot requires the runtime generation check
    return result


def set_beside_any(self, left: Node, right: Node) -> str:
    # what the left operand of an operator or a comparison is wanted as: a set of Any values where it
    # is a set display or comprehension and the right operand an Any value, in a module that opts in
    # to dynamic Any ({1} | x, {1} < x, {1} in xs), as it is where it flows into Any storage: a set
    # of typed elements could not become the Any value the operation takes (dynamic.py); else ""
    if (left.kind != "set" and left.kind != "setcomp") or not self.dyn_policy(left.line):
        return ""
    rebound: dict[str, bool] = {}
    walrus_names(left, rebound)
    if len(rebound) > 0:
        return ""  # (the right operand's dry run would read a name before the left one binds it)
    return "set[dyn]" if self.dyn_dry(right) == "dyn" else ""


def keeps_operand(n: Node) -> bool:
    # may expression n's value be an object that it reads, rather than a new number (a literal's,
    # an operation's that makes one): the left operand of x % m, whose result may be it
    return not (n.kind in ["int", "float", "True", "False", "cmp"] or (n.kind == "binop" and n.s != "%") or (n.kind == "unary" and n.s != "+"))


def operand_held(self, op: str, want: str) -> bool:
    # may an operand of binary operator op, whose result is wanted as want, be compiled by
    # left_operand: want is a closed union that gen_unumeric compiles no op of (unarith), so the
    # operation on an operand that is that union, as a conditional or boolean operand is
    # otherwise, is an error. (A comparison helper raises TypeError for it instead: gen_arith.
    # It stays that.) An operation the union has is not touched: its operands are the unions
    return is_union(unopt(want)) and unarith(op, want) and not self.curfn.cmpops


def operand_pair(self, op: str, a: Val, at: str, b: Val, bt: str) -> list[Val]:
    # the operands of a op b as the operation takes them. a is kept as a scalar where it is
    # the closed union at otherwise (left_operand's kept); b was compiled for that union, as
    # it is then, and is kept where it is the union bt, if bt is one. The operation runs on
    # the scalars, but for an operation that is compiled, or stays an error, for the union,
    # which gets the operands as those unions:
    # - an Any operand's operator takes the union (gen_arith), so it is what runs;
    # - a power, but for a literal exponent that is not negative: only then does it have its
    #   operand's type whatever its value (a power of ints is a float for a negative exponent,
    #   and ints raise for one here), so any other stays the union's, which has none
    exact = op != "**" or (b.lit and b.t == "int" and not b.v.startswith("-"))
    if (bt == "" and b.t == "dyn") or not unarith(op, at) or not exact:
        return [self.coerce(a, at), self.coerce(b, bt) if bt != "" else b]
    return [a, b]


def left_operand(self, n: Node, want: str, resultsoft: bool, kept: list[str]) -> Val:
    # n as an operand of a binary operator whose result is wanted as the closed union want
    # (operand_held), or as an arm or operand of such an operand. The union is the result's,
    # not the operand's: a conditional expression's arms and a boolean operation's operands
    # keep the scalar type they share (gen_ifexp's and gen_boolop's kept), so that the operation
    # runs on that type and its result is boxed where it is used. kept then takes the type n
    # has where it is no operand, which self.coerce() makes of the value; it takes nothing
    # where the value is of that type already, as any other expression's is
    if n.kind == "ifexp":
        self.line = n.line
        return self.ifexp(n, want, resultsoft or n is self.soft, kept)
    if n.kind == "boolop":
        self.line = n.line
        return self.boolop(n, False, want, resultsoft or n is self.soft, kept)
    return self.expr(n, want, resultsoft=resultsoft)


def boolop_type(self, op: str, at: str, bt: str, want: str = "") -> str:
    # the type of x op y (or, and) as a value, x an at and y a bt (gen_boolop), where it is
    # expected to be a want
    rt = at
    if not self.term and self.class_join(at, bt, want) != "":
        rt = self.class_join(at, bt, want)  # (objects of two classes of one hierarchy: of their base)
    if is_opt(at) or is_opt(bt) or bt == "None":
        # x or y with x T | None: a true x is a T; x or None, x and y: T | None
        rt = unopt(at) if op == "or" else at
        if not self.term and self.join(rt, bt) != "":
            rt = self.join(rt, bt)
    if not self.term and at != bt and self.join(at, bt) == "dyn":
        rt = "dyn"  # (either operand, the other boxed where it reaches the join: dynamic.py)
    if not self.term and at != bt and self.join(at, bt) == BIG:
        rt = BIG  # (an int and a promoting int: either one, as a promoting int)
    return rt


def scalar_arms(self, at: str, bt: str) -> bool:
    # are at and bt two of the scalar types int, float and str, the second of which no
    # conversion gives the first: arms of a conditional expression that only their union holds
    scalars = ["int", "float", "str"]
    return at in scalars and bt in scalars and at != bt and not self.widens(bt, at) and not self.converts(bt, at) and not self.boxes(bt, at)


def gen_ifexp(self, n: Node, want: str, resultsoft: bool = False, kept: list[str] | None = None) -> Val:
    # kept: see left_operand. Arms of one scalar type then make no union, and kept takes want;
    # arms of two types make it as they do otherwise, the first boxed at its edge once the
    # second is known
    st = self.static(n.kids[0])
    if st >= 0:
        self.static_reads(n.kids[0])
        arm = n.kids[1] if st == 1 else n.kids[2]
        if kept is not None:
            return left_operand(self, arm, want, resultsoft, kept)
        return self.expr(arm, want, resultsoft=resultsoft)
    c = self.cond(n.kids[0])
    l1 = self.label()
    l2 = self.label()
    l3 = self.label()
    self.cbr(c, l1, l2)
    pcall = self.pcall  # (what may change an attribute in one arm has not happened in the other: unions.py's path_undo)
    pmark = self.path_mark()
    self.place(l1)
    pre = self.narrow_by(n.kids[0], True)
    self.branch += 1  # (neither arm surely rebinds a template parameter whose argument is None)
    if kept is not None:
        # (an operand's arm is one too: the scalar it would keep, it keeps here or has boxed below)
        a = left_operand(self, n.kids[1], want, resultsoft, [])
    else:
        a = self.expr(n.kids[1], want, resultsoft=resultsoft)
    if is_vtuple(unopt(want)) or want == "dyn" or (is_aset(unopt(want)) and (self.widens(a.t, want) or a.t == EMPTYFS)):
        a = self.coerce(a, want)  # (construct the requested representation in its arm: a box, dynamic.py; a set or a frozenset as the AbstractSet wanted)
    keep = kept is not None and is_union(unopt(want)) and a.t in ["int", "float", "bool", "str", BIG]
    if not keep and ((is_fn(a.t) and is_callable(unopt(want))) or is_union(unopt(want))):
        a = self.coerce(a, want)  # (a function where a Callable is expected: made one in its arm)
    # an arm that ends the program (sys.exit()) has no edge to the join, and no value
    e1 = "" if self.term else self.cur
    ykeys: list[str] = []
    yvals: list[int] = []
    self.path_undo(pmark, ykeys, yvals)
    ycall = self.pcall
    self.pcall = pcall
    self.br(l3)
    self.place(l2)
    self.narrowed = pre
    self.narrow_by(n.kids[0], False)
    wb = want if want != "" else a.t
    if want == "" and n.kids[2].kind == "ifexp" and self.optional(a.t) != "":
        wb = self.optional(a.t)  # (x if c else y if d else None: T | None)
    if kept is not None:
        b = left_operand(self, n.kids[2], wb, resultsoft, [])
    else:
        b = self.expr(n.kids[2], wb, resultsoft=resultsoft)
    self.branch -= 1
    if is_vtuple(unopt(want)) or want == "dyn" or (is_aset(unopt(want)) and (self.widens(b.t, want) or b.t == EMPTYFS)):
        b = self.coerce(b, want)
    # (an operand's arms of one type, or an int and a promoting int, which join below: no union is made)
    same = keep and (b.t == a.t or self.join(a.t, b.t) == BIG)
    if not same and ((is_fn(b.t) and is_callable(unopt(want))) or is_union(unopt(want))):
        b = self.coerce(b, want)
    if keep and not same and e1 != "":
        a = self.convert_at(a, b.t, e1)  # (arms of two types after all: the first as the union, boxed at its edge)
        e1 = self.convedge
    self.narrowed = self.forget_walrus(pre, n.kids[1:])
    self.path_redo(ykeys, yvals)
    self.pcall = max(self.pcall, ycall)
    e2 = "" if self.term else self.cur
    t = b.t if e1 == "" or (a.t == "None" and e2 != "") else a.t
    if e1 != "" and e2 != "" and a.t != b.t and (want == "" or is_opt(want)) and is_opt(self.join(a.t, b.t)):
        t = self.join(a.t, b.t)  # x if c else None: T | None
    aclass = is_clsval(a.t) or self.refl_builtin_class(a.t) != ""
    bclass = is_clsval(b.t) or self.refl_builtin_class(b.t) != ""
    if e1 != "" and e2 != "" and a.t != b.t and aclass and bclass and is_clsval(self.join(a.t, b.t)):
        t = self.join(a.t, b.t)  # (class objects: of the nearest base class their classes have in common, or any class's)
    elif e1 != "" and e2 != "" and a.t != b.t and aclass and bclass and (unopt(want) == "type[object]" or self.refl_builtin_class(a.t) != "" or self.refl_builtin_class(b.t) != ""):
        t = "type[object]"  # (of classes without one, where any class's class object is wanted, or a builtin class is named)
    if e1 != "" and e2 != "" and a.t != b.t and self.join(a.t, b.t) == "dyn":
        t = "dyn"  # (an arm's dynamic value: the other's value boxed in its arm, dynamic.py)
    if e1 != "" and e2 != "" and a.t != b.t and self.join(a.t, b.t) == BIG:
        t = BIG  # (an int and a promoting int: the int made one in its arm, bigints.py)
    if e1 != "" and e2 != "" and a.t != b.t and want == "" and (is_tuple(a.t) or is_tuple(b.t)) and is_vtuple(self.join(a.t, b.t)):
        t = self.join(a.t, b.t)  # (tuples of other lengths: a runtime-length tuple, each made in its arm)
    if e1 != "" and e2 != "" and self.class_join(a.t, b.t, want) != "":
        t = self.class_join(a.t, b.t, want)  # (objects of two classes of one hierarchy: of their base)
    if e1 != "" and e2 != "" and a.t != b.t and want == "" and self.is_iface(self.iter_join(a.t, b.t)):
        t = self.iter_join(a.t, b.t)  # (distinct iterators: each boxed in its arm as their Iterator[T], interfaces.py)
    if e1 != "" and e2 != "" and want == "" and t == a.t and scalar_arms(self, a.t, b.t):
        t = self.union_type([a.t, b.t])  # (an int and a float, or a str and an int, where nothing expects a type: their union, each boxed in its arm, as a display's items join)
    wface = unopt(want)
    if e1 != "" and e2 != "" and a.t != b.t and t == a.t and self.is_iface(wface) and a.t in self.classes and not self.is_iface(a.t) and ((b.t in self.classes and not self.is_iface(b.t) and not self.derives(b.t, a.t)) or b.t == wface):
        t = wface  # (objects of classes the first's type cannot hold, or the second already the protocol's value, where one is expected: each boxed as it in its arm, interfaces.py)
    ph = Ins("phi", t, "")
    if e1 != "":
        a = self.convert_at(a, t, e1)  # (an int as an int | None: its box, made there)
        e1 = self.convedge  # (where a promoting int's test ended it: convert_at)
        self.incoming(ph, a.v, e1)
    if e2 != "":
        b = self.coerce(b, t)
        e2 = "" if self.term else self.cur  # (as for e1)
    if e2 != "":
        self.incoming(ph, b.v, e2)
    self.br(l3)
    self.place(l3)
    if t == "None":
        return Val("null", "None")  # (None either way)
    result = Val(self.phi(ph), t)
    if kept is not None and same:
        kept.append(want)  # (the arms' boxes are the union: what the value is where it is no operand)
    if not self.idhere() or not numeric_identity(t):
        return result
    values = [a] if e1 != "" else []
    edges = [e1] if e1 != "" else []
    if e2 != "":
        values.append(b)
        edges.append(e2)
    return self.numeric_phi(result, values, edges)

def gen_boolop(self, n: Node, ascond: bool, want: str, resultsoft: bool = False, kept: list[str] | None = None) -> Val:
    # Python semantics: `a or b` yields a if a is truthy, else b (same static type)
    # kept: see left_operand; an operand that takes want is an operand as well. Where the left
    # one keeps a scalar, the right one is compiled for the union the left one is otherwise, as
    # it is then: operands of one scalar type make no union, and kept takes the type the
    # operation has of those unions; others are made the unions, the left one at its edge
    c0 = n.kids[0]
    c1 = n.kids[1]
    if n.s == "or" and c0.kind == "cmp" and c0.s == "is" and c1.kind == "cmp" and c1.s == "==" and c0.kids[0].kind == "name" and c0.kids[1].kind == "name" and c1.kids[0].kind == "name" and c1.kids[1].kind == "name" and c0.kids[0].s == c1.kids[0].s and c0.kids[1].s == c1.kids[1].s and (self.isnum(self.static_type(c0.kids[0])) or self.static_type(c0.kids[0]) == BIG) and (self.isnum(self.static_type(c0.kids[1])) or self.static_type(c0.kids[1]) == BIG):
        # x is y or x == y, the identity-or-equality test, on numbers, promoting ints too (whose
        # 'is' alone is not supported: gen_big_compare): x == y (numbers have no identity here;
        # see the deviation about NaN)
        return Val(self.cond(c1), "bool") if ascond else self.expr(c1, want, resultsoft=resultsoft)
    st = self.static(n.kids[0])
    if st >= 0:
        # a static test on the left: it is the value if it decides, else the right operand
        # (where the test is not compiled, static_reads() reads its classes)
        if (st == 1) == (n.s == "or") and not ascond:
            if kept is not None:
                return left_operand(self, n.kids[0], want, resultsoft, kept)
            return self.expr(n.kids[0], want, resultsoft=resultsoft)
        self.static_reads(n.kids[0])
        if (st == 1) == (n.s == "or"):
            return Val("true" if st == 1 else "false", "bool")
        if ascond:
            return Val(self.cond(n.kids[1]), "bool")
        if kept is not None:
            return left_operand(self, n.kids[1], want, resultsoft, kept)
        return self.expr(n.kids[1], want, resultsoft=resultsoft)
    at = ""  # (the union a is otherwise, where it is kept as a scalar)
    if ascond:
        a = Val(self.cond(n.kids[0]), "bool")
    elif kept is not None:
        ka: list[str] = []
        a = left_operand(self, n.kids[0], want, resultsoft, ka)
        at = ka[0] if len(ka) > 0 else ""
    else:
        a = self.expr(n.kids[0], want, resultsoft=resultsoft)
    if a.t == "None":
        # None is false: `None and b` is None without evaluating b, `None or b` is b
        if n.s == "or":
            if kept is not None:
                return left_operand(self, n.kids[1], want, resultsoft, kept)
            return self.expr(n.kids[1], want, resultsoft=resultsoft)
        return Val("null", "None")
    c = self.truth(a)
    if self.term:
        self.place(self.label())
    e1 = self.cur
    l2 = self.label()
    l3 = self.label()
    if n.s == "and" and BIG in a.t and not ascond:
        # x and y with x a promoting int: a false x is narrowed where it goes to the join (e1),
        # if the join holds 64-bit ints (convert_at), and a true one, which goes to y, is not
        e1 = self.label()
        self.cbr(c, l2, e1)
        self.place(e1)
        self.br(l3)
    elif n.s == "and":
        self.cbr(c, l2, l3)
    elif (is_sopt(a.t) or BIG in a.t) and not ascond:
        # x or y with x an int | None: a true x is unboxed where it goes to the join (e1), and a
        # promoting int narrowed there (as for and)
        e1 = self.label()
        self.cbr(c, e1, l2)
        self.place(e1)
        self.br(l3)
    else:
        self.cbr(c, l3, l2)
    self.place(l2)
    pre = self.narrow_by(n.kids[0], n.s == "and")
    self.branch += 1
    bt = ""  # (as at, of b)
    if ascond:
        b = Val(self.cond(n.kids[1]), "bool")
    elif at != "":
        kb: list[str] = []
        b = left_operand(self, n.kids[1], at, resultsoft, kb)
        bt = kb[0] if len(kb) > 0 else ""
    else:
        b = self.expr(n.kids[1], a.t, resultsoft=resultsoft)
    self.branch -= 1
    self.narrowed = self.forget_walrus(pre, n.kids[1:])
    # a right operand that ends the program (sys.exit()) has no edge to the join, and no value
    kt = ""
    if at != "" and (self.term or b.t == a.t or self.join(a.t, b.t) == BIG):
        kt = boolop_type(self, n.s, at, bt if bt != "" else b.t)
    elif at != "":
        a = self.convert_at(a, at, e1)
        e1 = self.convedge
        b = self.coerce(b, bt) if bt != "" else b
    rt = a.t if ascond else boolop_type(self, n.s, a.t, b.t, want)
    ph = Ins("phi", rt, "")
    if not ascond and (self.converts(a.t, rt) or narrows(a.t, rt)):
        a = self.convert_at(a, rt, e1)
        e1 = self.convedge  # (where a promoting int's test ended it: convert_at)
    self.incoming(ph, a.v, e1)
    if not self.term:
        b = self.coerce(b, rt)
        self.incoming(ph, b.v, self.cur)
    e2 = "" if self.term else self.cur
    self.br(l3)
    self.place(l3)
    result = Val(self.phi(ph), rt)
    if kept is not None and kt != "":
        kept.append(kt)
    if not self.idhere() or not numeric_identity(rt):
        return result
    return self.numeric_phi(result, [a, b] if e2 != "" else [a], [e1, e2] if e2 != "" else [e1])

def gen_unary(self, n: Node) -> Val:
    op = n.s
    e = n.kids[0]
    if op == "not":
        return Val(self.scalar('xor', [Val(self.cond(e), 'bool'), Val('true', 'bool')]), "bool")
    if op == "-" and (e.kind == "int" or e.kind == "float"):
        return self.expr(mk(e.kind, "-" + e.s, e.line, []), "")
    v = self.expr(e, "")
    if self.curfn.cmpops:
        if self.term and v.v == "undef":
            return Val("undef", "int")
        error = comparison_invalid("unary" + op, v.t)
        if error != "" and v.infer_from == "":
            self.raise_("TypeError", self.sconst(error))
            return Val("undef", "int")
    if v.t == "dyn":
        return self.dyn_unary(op, v)  # (dynamic.py)
    if is_union(unopt(v.t)):
        return self.unumeric(op, v, Val("", ""), "", True)
    if is_sopt(v.t):
        v = self.unwrap(v, f"TypeError: bad operand type for unary {op}: 'NoneType'")
    if v.t == "int" and v.lit and dynamic_program() and (op == "-" or op == "~"):
        folded = folded_int("-" if op == "-" else "^", "0" if op == "-" else "-1", v.v)
        if folded != "":
            return self.expr(mk("int", folded, n.line, []), "")
    if v.t == BIG or (op == "-" and (v.t == "int" or v.t == "bool") and self.int_policy(n.line)):
        return self.big_unary(op, v)  # (promoting ints: bigints.py)
    v = self.as_int(v)
    if v.t == "int" and op == "-":
        return Val(self.iop("-", "0", v.v), "int")
    if v.t == "int" and op == "~":
        return Val(self.scalar('xor', [Val(v.v, 'int'), Val('-1', 'int')]), "int")
    if v.t == "float" and op == "-":
        return Val(self.scalar('fneg', [Val(v.v, 'float')]), "float")
    if (v.t == "int" or v.t == "float") and op == "+":
        return v
    m = UNARY[op]
    if v.t in self.classes and m in self.classes[v.t].methods:
        self.notnone(v, f"TypeError: bad operand type for unary {op}: 'NoneType'")
        r = self.call_fn(self.classes[v.t].methods[m], [v], [])
        if v.t == COMPLEXC:
            self.nn[r.v] = True  # (lib's __neg__ makes an object, its __pos__ returns the one it got)
        return r
    if v.infer_from != "":
        self.err(f"cannot infer what {v.infer_from}() returns: its recursive return type is unresolved; annotate its return type")
    self.err(f"bad operand type for unary {op}: '{tname(v.t)}'")
    return v

def gen_dunder(self, op: str, a: Val, b: Val, shown: str = "") -> Val:
    # operator overloading: guard unsupported reflected dispatch before selecting __add__ & co
    m = DUNDER.get(op, "")
    if m != "" and (a.t in self.nts or b.t in self.nts):
        r = self.ntop(op, a, b, shown)
        if r.t != "":
            return r
    if op in REFL and (a.t in self.classes or b.t in self.classes):
        return self.richcmp(op, a, b)
    if (op == "==" or op == "!=") and a.t == "None" and b.t in self.classes:
        # None == x: None's own __eq__ declines, so CPython asks x
        bm = self.classes[b.t].methods
        if m in bm and self.cmp_method(b.t, m, "None") != "":
            return self.eqcall(bm[m], op == "==", b, a)
        if op == "!=" and b.t not in self.nts and self.bkind(b.t) == "" and self.cmp_method(b.t, "__eq__", "None") != "":
            # (not a NamedTuple's: its __ne__ is tuple's, which never calls its __eq__)
            return Val(self.scalar('xor', [Val(self.eqcall(bm['__eq__'], True, b, a).v, 'bool'), Val('true', 'bool')]), "bool")
        return Val("", "")
    if (op == "==" or op == "!=") and (a.t == "int" or a.t == "float" or a.t == "bool" or a.t == "str" or a.t == BIG) and b.t in self.classes and self.classes[b.t].exc == "":
        # x == o for a number or str x: its own __eq__ declines an object, so CPython asks o's,
        # as for None above (and o's __ne__ for !=, else not its __eq__). An o that is None
        # equals no number or str (eqcall). A method that cannot take x stays cmp2's error.
        bm = self.classes[b.t].methods
        if m in bm and self.cmp_method(b.t, m, a.t) != "":
            return self.eqcall(bm[m], op == "==", b, a)
        if op == "!=" and m not in bm and b.t not in self.nts and self.bkind(b.t) == "" and self.cmp_method(b.t, "__eq__", a.t) != "":
            return Val(self.scalar('xor', [Val(self.eqcall(bm['__eq__'], True, b, a).v, 'bool'), Val('true', 'bool')]), "bool")
        return Val("", "")
    # (two specializations of one class template are one class to CPython)
    same = a.t == b.t or (self.tmpl_of(a.t) != "" and self.tmpl_of(a.t) == self.tmpl_of(b.t))
    sh = shown if shown != "" else op
    if op == "**":
        # A builtin numeric exponent cannot supply a user reflected method or subclass
        # priority. Keep object/object and reflected power outside this bounded dispatch.
        if a.t in self.classes and self.isnum(b.t) and "__pow__" in self.classes[a.t].methods:
            self.none_operand(shown if shown != "" else "** or pow()", a, b)
            return self.call_fn(self.classes[a.t].methods["__pow__"], [a], [self.vnode(b)])
        if shown != "**=" and b.t in self.classes and (a.t == "int" or a.t == "float" or a.t == "bool" or a.t == BIG) and "__rpow__" in self.classes[b.t].methods:
            # A builtin number to an object's power: the number's own method declines an object,
            # so CPython calls the object's reflected one, as for the other operators below.
            self.notnone(b, f"TypeError: unsupported operand type(s) for ** or pow(): '{tname(a.t)}' and 'NoneType'")
            return self.call_fn(self.classes[b.t].methods["__rpow__"], [b, a], [])
        # CPython calls a.__ipow__(b) (**=), a.__pow__(b), else b.__rpow__(a) (b of another class)
        pw = ""
        for x, n in [(a, "__ipow__" if shown == "**=" else ""), (a, "__pow__"), (b, "__rpow__" if not same else "")]:
            if pw == "" and x.t in self.classes and n in self.classes[x.t].methods:
                pw = f"{tname(x.t)}.{n}"
        # An object to an object's power is its __pow__, as a + b is a.__add__(b): the checks
        # below reject the pairs whose reflected method CPython would ask first. a **= b is that
        # too where no class a may be of defines __ipow__; a reflected-only pair stays rejected.
        forward = a.t in self.classes and b.t in self.classes and "__pow__" in self.classes[a.t].methods
        if forward and shown == "**=":
            forward = len([c for c in self.classes.values() if "__ipow__" in c.methods and (c.name == a.t or self.derives(c.name, a.t))]) == 0
        if pw != "" and not forward:
            self.err(f"** and pow() of objects are not supported ({tname(unopt(a.t))} {sh} {tname(b.t)} calls {pw})")
        if forward:
            self.none_operand("** or pow()", a, b)
            m = "__pow__"
    rm = "__r" + m[2:]
    if op == "*" and (a.t == "str" or a.t == "bytes" or is_list(a.t)) and self.enum_intlike(b.t) and "__index__" in self.classes[b.t].methods:
        # seq * member of an IntEnum or IntFlag, an int to CPython, whose int.__rmul__ declines a
        # sequence: the sequence repeats itself by the member's __index__() (arith), not by the
        # reflected method lib/enum.py gives the member for numbers on its left
        return Val("", "")
    if op == "+" and a.t == "str" and b.t in self.classes and self.enum_builtin(b.t) == "str" and " enum str" in self.classes[b.t].fpos:
        # str + a StrEnum member: CPython's str concatenates the member as the str it is, its
        # payload (not _value_, which code may rebind), and no reflected method runs (str has
        # none, so the member's class gives none: lib/enum.py); a None one is str's TypeError
        self.notnone(b, 'TypeError: can only concatenate str (not "NoneType") to str')
        held = self.mem_load(Val(self.fgep(b, self.classes[b.t].fpos[" enum str"]), "&str"))
        return self.arith("+", a, held, shown)
    if m != "" and op != "==" and op != "!=" and b.t in self.classes and (a.t == "int" or a.t == "float" or a.t == "bool" or a.t == BIG) and rm in self.classes[b.t].methods:
        # A builtin number on the left has no method for an object: CPython calls the object's
        # reflected method, with the operands evaluated left to right as they are here. No class is
        # on the left, so no forward method or subclass priority can apply. An augmented
        # assignment rebinds its number to the method's result: it is this call where the result
        # is a number of the type the target holds (n += member of an IntEnum), and is still
        # rejected below where it is of another type. A None object raises CPython's TypeError,
        # which names both operands' types.
        if shown == "" or shown == op or self.dry(mk("call", "", self.line, [mk("attr", rm, self.line, [self.vnode(b)]), self.vnode(a)]), "") == a.t:
            self.notnone(b, f"TypeError: unsupported operand type(s) for {sh}: '{tname(a.t)}' and 'NoneType'")
            return self.call_fn(self.classes[b.t].methods[rm], [b, a], [])
    if op == "|" and (shown == "" or shown == op) and is_dict(a.t) and b.t in self.classes and rm in self.classes[b.t].methods and dyn_xmap(self, b.t):
        # A dict on the left of | and one of lib's mappings on the right (an OrderedDict, Counter,
        # defaultdict or mapping proxy, as dyn_xmap names them): CPython asks the mapping's
        # reflected method first where its class overrides dict's (odict_or, defdict_or), and
        # after dict's |, which declines what is no dict, for a proxy (mappingproxy_or). A Counter's
        # is dict's own, whose new dict of both operands' items its __ror__ makes the same. The
        # operands are evaluated left to right, as here; a None mapping raises CPython's TypeError
        self.notnone(b, "TypeError: unsupported operand type(s) for |: 'dict' and 'NoneType'")
        return self.call_fn(self.classes[b.t].methods[rm], [b, a], [])
    if m != "" and op != "==" and op != "!=" and b.t in self.classes and not (op == "%" and a.t == "str"):
        # A base-typed value may hold a subclass on either side. Python gives a strict
        # subclass's distinct reflected method priority over the left forward method,
        # including when it overrides a reflected method already present on the base.
        # Reject any such possible pair until reflected arithmetic is implemented.
        left = [a.t]
        right = [b.t]
        if a.t in self.classes and self.classes[a.t].tag > 0:
            left = [c.name for c in self.classes.values() if c.tag > 0 and self.derives(c.name, a.t)]
        if self.classes[b.t].tag > 0:
            right = [c.name for c in self.classes.values() if c.tag > 0 and self.derives(c.name, b.t)]
        for at in left:
            for bt in right:
                pair_same = at == bt or (self.tmpl_of(at) != "" and self.tmpl_of(at) == self.tmpl_of(bt))
                if pair_same or rm not in self.classes[bt].methods:
                    continue
                # (lib's complex has these methods for dynamic Any values only: CPython's declines
                # an object of another class, whose reflected method then runs)
                reflected = at not in self.classes or m not in self.classes[at].methods or at == COMPLEXC
                if at in self.classes and self.derives(bt, at):
                    reflected = reflected or rm not in self.classes[at].methods or self.classes[bt].methods[rm] is not self.classes[at].methods[rm]
                if reflected:
                    self.err(f"reflected operator methods are not supported ({tname(unopt(at))} {sh} {tname(bt)} calls {tname(bt)}.{rm})")
    if a.t not in self.classes:
        return Val("", "")
    ms = self.classes[a.t].methods
    if m in ms and (op == "==" or op == "!=") and self.lenient and self.cmp_method(a.t, m, b.t) == "":
        return Val("", "")
    em = m if m in ms else "__eq__" if op == "!=" and "__eq__" in ms else ""
    if (op == "==" or op == "!=") and em != "" and ms[em].synthetic and self.is_dc(ms[em].cls) and self.object_eq(a.t, b.t) and (self.tmpl_of(a.t) == "" or self.tmpl_of(a.t) != self.tmpl_of(b.t)):
        # (what @dataclass writes returns NotImplemented for an object of another class and for
        # a value of a builtin type, which its parameter does not take: cmp2 goes on to the
        # other operand's reflected method, else to identity, as cmp_pick skips it. Two
        # specializations of one class template are one class to CPython: not declined)
        return Val("", "")
    if m in ms and (op == "==" or op == "!="):
        return self.eqcall(ms[m], op == "==", a, b)
    if m in ms:
        self.none_operand(shown if shown != "" else op, a, b)
        return self.call_fn(ms[m], [a, b], [])
    if op == "!=" and "__eq__" in ms and a.t not in self.nts and self.bkind(a.t) == "":
        # (object's __ne__, which inverts __eq__; a NamedTuple's is tuple's, which declines what
        # is no tuple, and cmp2 goes on to the other operand's method, else to identity)
        return Val(self.scalar('xor', [Val(self.dunder('==', a, b).v, 'bool'), Val('true', 'bool')]), "bool")
    return Val("", "")

def gen_ntop(self, op: str, a: Val, b: Val, shown: str) -> Val:
    # a op b with a NamedTuple operand: tuple's methods, which compare it (with tuples and
    # other NamedTuples), concatenate and repeat it as the tuple of its fields, unless its class
    # defines the operator; Val("", "") where the class's own method or no method applies
    m = DUNDER[op]
    rm = DUNDER[REFL[op]] if op in REFL else m if op == "==" or op == "!=" else "__r" + m[2:]
    tl = (a.t in self.nts or is_tuple(a.t)) and (b.t in self.nts or is_tuple(b.t))
    if a.t in self.nts and m in self.classes[a.t].methods:
        return Val("", "")  # (CPython calls it first, also with a tuple or another NamedTuple)
    cmp = op in REFL or op == "==" or op == "!="
    if b.t in self.nts and rm in self.classes[b.t].methods and (is_tuple(a.t) if cmp else a.t != b.t):
        # (CPython asks a tuple's subclass first, and b's __radd__ & co where a has no __add__)
        self.err(f"{short(b.t)}.{rm} with a {typestr(a.t)} operand is not supported")
    if tl and (op == "==" or op == "!="):
        return self.nt_eq(op, a, b)
    if tl and cmp:
        return self.richcmp(op, a, b)
    if (op == "+" and tl) or (op == "*" and (a.t == "int" or b.t == "int")):
        sh = shown if shown != "" else op
        self.none_operand(sh, a, b)  # (None on the left)
        self.notnone(b, 'TypeError: can only concatenate tuple (not "NoneType") to tuple' if op == "+" else f"TypeError: unsupported operand type(s) for {sh}: 'int' and 'NoneType'")
        return self.arith(op, self.ntup(a, True), self.ntup(b, True), shown)
    return Val("", "")

def gen_ntup(self, v: Val, known: bool = False) -> Val:
    # a NamedTuple as tuple's methods see it: the tuple of its fields (a tuple | None if it
    # may be None and is not known not to be here); any other value as it is
    if v.t not in self.nts:
        return v
    ci = self.classes[v.t]
    maybe = v.v not in self.nn and not known
    l0 = self.cur
    lread = self.label() if maybe else ""
    lend = self.label() if maybe else ""
    if maybe:
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, lend, lread)
        self.place(lread)
    t = self.tuple_([self.getfield(v, Val(self.fgep(v, ci.fpos[x]), ci.ftypes[x]), x) for x in ci.fields])
    if not maybe:
        return t
    if BIG in t.t:
        t = self.big_tuple_narrow(t)  # (a tuple | None holds 64-bit ints: bigints.py, NARROW)
    l1 = self.cur
    self.br(lend)
    self.place(lend)
    ph = Ins("phi", self.optional(t.t), "")
    self.incoming(ph, "null", l0)
    self.incoming(ph, t.v, l1)
    return Val(self.phi(ph), ph.t)

def gen_nt_wide(self, v: Val) -> bool:
    # whether ntup would narrow the promoting ints of NamedTuple v to 64-bit ints: where v may be
    # None, as the tuple | None it then gives holds them (bigints.py, NARROW). Where an operation
    # compares or formats v's fields as a tuple's, it tests v for None first and reads them as they
    # are (ntup, known): narrowed, they would raise OverflowError past 64 bits and never equal a
    # promoting int (#1439)
    if v.t not in self.nts or v.v in self.nn:
        return False
    ci = self.classes[v.t]
    return BIG in self.ctype("tuple", [ci.ftypes[x] for x in ci.fields])

def gen_nt_eq(self, op: str, a: Val, b: Val) -> Val:
    # a == b or a != b of NamedTuples and tuples, compared as tuples (ntup); one whose fields ntup
    # would narrow (nt_wide) is None where it is None, else the tuple of its fields as they are
    v = a if self.nt_wide(a) else b if self.nt_wide(b) else Val("", "")
    if v.t == "":
        return self.cmp2(op, self.ntup(a), self.ntup(b))
    left = v is a
    none = self.label()
    some = self.label()
    end = self.label()
    ph = Ins("phi", "bool", "")
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, none, some)
    self.place(none)
    nv = Val("null", "None")
    r = self.nt_eq(op, nv if left else a, b if left else nv)
    if not self.term:
        self.incoming(ph, r.v, self.cur)
    self.br(end)
    self.place(some)
    t = self.ntup(v, True)
    r = self.nt_eq(op, t if left else a, b if left else t)
    if not self.term:
        self.incoming(ph, r.v, self.cur)
    self.br(end)
    self.place(end)
    if len(ph.a) == 0:
        self.unreachable()
        return Val("undef", "bool")
    return Val(self.phi(ph), "bool")

def gen_cmp_method(self, t: str, m: str, other: str) -> str:
    # m, if class t defines it as a binary method that accepts an operand of type other
    if t not in self.classes or m not in self.classes[t].methods:
        return ""
    f = self.classes[t].methods[m]
    if (f.bad != "" and not self.lenient) or (f.bad == "" and len(f.params) == 2 and (self.widens(other, f.ptypes[1]) or f.ptypes[1] == "")):
        return m  # (a method that cannot be compiled: the call reports why; see desc. A template takes any operand)
    if f.bad == "" and len(f.params) == 2 and self.object_union(f.ptypes[1]) and self.uboxes(other, f.ptypes[1]):
        return m  # (a parameter that is a union of objects and scalars takes a member, boxed as a call boxes it)
    if f.bad == "" and len(f.params) == 2 and f.ptypes[1] == "dyn" and self.dyn_boxable(other) == "":
        return m  # (an Any parameter, in a module that compiles Any so: the operand boxed, dynamic.py)
    if f.bad == "" and len(f.params) == 2 and bparameter(self, f, 1, other):
        return m  # (the subclass itself, with a list/dict annotation: call_fn specializes it)
    if f.bad == "" and len(f.params) == 2 and ((other == "int" and (f.ptypes[1] == BIG or f.ptypes[1] == BIGOPT)) or (other == BIG and self.widens("int", f.ptypes[1]))):
        return m  # (an int as a promoting int, and a promoting int as a 64-bit int, NARROW past 64 bits: as a call converts them, bigints.py)
    return ""

def gen_exc_kinds(self, t: str) -> list[str]:
    # the exception classes an object of exception class t may be of, where one has a
    # comparison method, which inherit_cmp tells apart by their ExcClass as it does ordinary
    # classes by their tag (a subclass's method, or its reflected one first); else []
    if t not in self.classes or self.classes[t].exc == "":
        return []
    cs = [c.name for c in self.classes.values() if c.exc != "" and self.derives(c.name, t)]
    for c in cs:
        if any([DUNDER[o] in self.classes[c].methods for o in ICMP]):
            return cs
    return []

def gen_cmp_kinds(self, t: str) -> list[str]:
    # the classes an object of class t may be of, which inherit_cmp compares it as: by the tag
    # of an ordinary class, by the ExcClass of an exception class (exc_kinds)
    if self.classes[t].tag != 0:
        return [c.name for c in self.classes.values() if c.tag != 0 and self.derives(c.name, t)]
    ks = self.exc_kinds(t)
    return ks if len(ks) > 0 else [t]

def gen_enum_intlike(self, c: str) -> bool:
    # is c an int-like enum class (lib/enum.py's IntEnum or IntFlag, or one derived from them),
    # whose members' int methods take each other's members, as int's take ints
    return c in self.classes and (("enum$IntEnum" in self.classes and self.derives(c, "enum$IntEnum")) or ("enum$IntFlag" in self.classes and self.derives(c, "enum$IntFlag")) or c == "enum$IntEnum" or c == "enum$IntFlag")

def gen_enum_builtin(self, c: str) -> str:
    # The scalar type an enum subclasses in CPython, whose original payload is
    # separate from the enum object's mutable _value_ attribute.
    if self.enum_intlike(c):
        return "int"
    return "str" if c in self.classes and "enum$StrEnum" in self.classes and self.derives(c, "enum$StrEnum") else ""

def gen_enum_scalar(self, at: str, bt: str) -> bool:
    # A pair whose builtin scalar comparison can consume an enum's immutable
    # payload. Its custom method keeps its Python subclass priority.
    a = self.enum_builtin(at)
    b = self.enum_builtin(bt)
    return (a == "int" and (b == "int" or bt in ["int", "float", "bool", BIG])) or (b == "int" and at in ["int", "float", "bool", BIG]) or (a == "str" and (b == "str" or bt == "str")) or (b == "str" and at == "str")

def gen_enum_compare(self, op: str, a: Val, b: Val, lenient: bool = False) -> Val:
    # Split an optional scalar before class dispatch. None still reaches an enum's
    # custom method, so the generic optional-number shortcut is not sufficient.
    # Keep tuple searches' leniency through each split: an incompatible method
    # annotation remains a nonmatch instead of rejecting a previously valid search.
    v = a if is_opt(a.t) else b
    if not is_opt(v.t):
        return self.inherit_cmp(op, a, b, lenient)
    none = self.label()
    some = self.label()
    end = self.label()
    ph = Ins("phi", "bool", "")
    self.cbr(self.isnull(v), none, some)
    self.place(none)
    n = Val("null", "None")
    r = self.enum_compare(op, n if v is a else a, b if v is a else n, lenient)
    if not self.term:
        self.incoming(ph, r.v, self.cur)
        self.br(end)
    self.place(some)
    value = self.deref(v)
    r = self.enum_compare(op, value if v is a else a, b if v is a else value, lenient)
    if not self.term:
        self.incoming(ph, r.v, self.cur)
        self.br(end)
    self.place(end)
    return Val(self.phi(ph), "bool")


CMPDUNDERS = ["__eq__", "__ne__", "__lt__", "__le__", "__gt__", "__ge__"]

def declines_in(ns: list[Node]) -> bool:
    # does one of statements ns return NotImplemented (the code of a def, lambda or class
    # inside them aside)
    for n in ns:
        if n.kind == "def" or n.kind == "lambda" or n.kind == "class":
            continue
        if n.kind == "return" and len(n.kids) == 1 and n.kids[0].kind == "name" and n.kids[0].s == "NotImplemented":
            return True
        if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == "__pys_ordering":
            return True  # (a method the loader wrote for @total_ordering: ordering)
        if declines_in(n.kids):
            return True
    return False

def gen_may_decline(self, f: FnInfo) -> bool:
    # may f return NotImplemented: is it a comparison method (__eq__, __lt__, ...) whose own
    # code has that return statement (decline compiles it where it is reached)
    if f.mayd < 0:
        f.mayd = 1 if f.cls in self.classes and f.name in CMPDUNDERS and f.node.kind == "def" and declines_in(f.node.kids[2].kids) else 0
    return f.mayd == 1

def gen_decl_flag(self) -> str:
    # the hidden variable a comparison method sets as it returns NotImplemented (decline). Only
    # the comparison that called it reads it (concrete_cmp), and clears it before each such
    # call: a call that leaves it set finds no reader, which the next comparison's clearing
    # makes harmless
    if not self.declflag:
        self.declflag = True
        self.global_var("@d.declined", "bool")
    return "@d.declined"

def gen_declining_call(self, f: FnInfo, me: Val, arg: Val, direct: bool, decl: list[bool]) -> Val:
    # f(me, arg) of a comparison method that may return NotImplemented (may_decline), as a bool.
    # decl takes True, and decl_flag's variable is cleared before the code of the call, for the
    # caller to read after it; unless the one function called is compiled and has no such
    # return for these operands: the call is then as it was before methods could decline, and
    # as one that takes the result as it is, which decline rejects
    got: list[FnInfo] = []
    if self.term:
        self.place(self.label())  # (dead code: in a block of its own, as add starts one)
    blk = self.blk
    at = len(blk.code)
    r = self.coerce(self.call_fn(f, [me, arg], [], direct=direct, got=got), "bool")
    if len(got) == 1 and (got[0].inst or got[0].ll in self.compiled) and not got[0].declines and got[0].ll not in self.building:
        got[0].plain = where(self.line)
        return r
    clear = Ins("mach.store", "", "")  # (mstore, before the code of the call)
    clear.a = [Val(self.decl_flag(), "%ptr"), Val("false", "bool")]
    clear.line = self.line
    blk.code.insert(at, clear)
    decl.append(True)
    return r

def gen_ordering(self, args: list[Node]) -> Val:
    # __pys_ordering(self, other, "__lt__") of a method the loader wrote for @total_ordering
    # (functools_classes), which a class's own code cannot name (__pys... is private to its
    # class there): type(self).__lt__(self, other), as CPython's functools calls the class's
    # own ordering method. Where that returned NotImplemented the method written returns it too:
    # it returns False here, with decl_flag's variable as its callee left it (decline). A call
    # that takes this method's result as it is (call_fn's plain), compiled before it was known to
    # decline, as where the class's own method calls it while this one is compiled, would read
    # that False: it is rejected, as decline rejects it. Else this is what the callee returned,
    # a bool
    if self.curfn.cls not in self.classes or self.curfn.name not in ["__lt__", "__le__", "__gt__", "__ge__"] or len(args) != 3 or args[2].kind != "str" or self.ret != "bool" or len(self.exits) > 0:
        self.err("name '__pys_ordering' is not defined")
    me = self.expr(args[0], "")
    other = self.expr(args[1], "")
    decl: list[bool] = []
    r = self.declining_call(self.classes[me.t].methods[args[2].s], me, other, False, decl)
    if len(decl) == 0:
        return r
    if self.curfn.plain != "":
        self.err(f"{short(self.curfn.cls)}.{self.curfn.name}() returns NotImplemented, which only a comparison of objects (==, <, ...) reads: the call at {self.curfn.plain}, which takes its result as it is, is not supported")
    self.curfn.declines = True
    lret = self.label()
    lgo = self.label()
    self.cbr(self.mload('bool', self.decl_flag()), lret, lgo)
    self.place(lret)
    self.ret_(Val("false", "bool"))
    self.place(lgo)
    return r

def gen_cmp_cands(self, op: str, at: str, bt: str) -> list[list[str]]:
    # every method CPython tries for op between objects of the concrete classes at and bt, in
    # its order (each as cmp_pick gives the first): the next is called where one returns
    # NotImplemented
    right = (at in self.classes and bt in self.classes and at != bt and self.derives(bt, at)) or (at in ["int", BIG] and self.enum_intlike(bt)) or (at == "str" and self.enum_builtin(bt) == "str")
    sides = ["b", "a"] if right else ["a", "b"]
    methods = [DUNDER[REFL[op]] if op in REFL else DUNDER[op], DUNDER[op]] if right else [DUNDER[op], DUNDER[REFL[op]] if op in REFL else DUNDER[op]]
    out: list[list[str]] = []
    for i in range(2):
        lt = bt if sides[i] == "b" else at
        rt = at if sides[i] == "b" else bt
        m = methods[i]
        inv = ""
        if lt in ["int", "float", "bool", BIG, "str"] and self.enum_scalar(lt, rt):
            out.append([sides[i], "@scalar", ""])
            continue
        if lt in self.classes:
            ms = self.classes[lt].methods
            if op == "!=" and m not in ms and "__eq__" in ms and lt not in self.nts and self.bkind(lt) == "":
                m = "__eq__"
                inv = "!"
            if m in ms and ms[m].synthetic and self.is_dc(ms[m].cls) and lt != rt:
                continue
            if m in ms and ms[m].cls == COMPLEXC and rt != COMPLEXC and (rt == "None" or rt in self.classes) and not self.enum_intlike(rt):
                continue  # (complex declines a foreign object; int-like enums compare by payload)
            if m in ms and self.enum_scalar(lt, rt) and lib_source(ms[m].node.line, self.libdir, "enum.py"):
                out.append([sides[i], "@scalar", ""])
                continue  # (inherited scalar slots do not call a custom __eq__ for __ne__)
            if m in ms and lib_source(ms[m].node.line, self.libdir, "enum.py") and (rt == "None" or (rt in self.classes and not self.derives(rt, ms[m].cls) and not (self.enum_intlike(ms[m].cls) and self.enum_intlike(rt)))):
                continue
            if m in ms:
                out.append([sides[i], m, inv])
    return out

def gen_cmp_declining(self, op: str, at: str, bt: str) -> bool:
    # may a method that op calls for operands of types at and bt return NotImplemented: the
    # method of at's class, or the reflected one of bt's (a != b: __eq__ where a class has no
    # __ne__)
    for side in range(2):
        t = at if side == 0 else bt
        m = DUNDER[op] if side == 0 or op not in REFL else DUNDER[REFL[op]]
        if t in self.classes:
            ms = self.classes[t].methods
            if op == "!=" and m not in ms and "__eq__" in ms and t not in self.nts and self.bkind(t) == "":
                m = "__eq__"
            if m in ms and self.may_decline(ms[m]):
                return True
    return False

def gen_cmp_stage(self, op: str, at: str, bt: str, stage: int) -> list[str]:
    # what concrete_cmp compiles at a stage of inherit_cmp for objects of the concrete classes at
    # and bt: at stage 0 cmp_pick's method, and at stage n, which runs where the methods of the
    # stages before it all returned NotImplemented, the next one of cmp_cands; [] after the last
    # (identity or TypeError, as where neither class has a method); ["never"] where the pair
    # does not reach the stage, a method before it having no such return statement
    if stage == 0:
        return self.cmp_pick(op, at, bt)
    cs = self.cmp_cands(op, at, bt)
    for i in range(stage):
        if i >= len(cs) or cs[i][1] == "@scalar" or not self.may_decline(self.classes[at if cs[i][0] == "a" else bt].methods[cs[i][1]]):
            return ["never"]
    return cs[stage] if stage < len(cs) else []

def gen_object_eq(self, at: str, bt: str) -> bool:
    # are at and bt the types of an object of a class of the program and of an object of another
    # such class or a value of a builtin type, which == and != compare as CPython does where no
    # rule of cmp2 does, by inherit_cmp: the left operand's method, else the right operand's
    # reflected one, and where neither class has one, or both decline, their identity, which a
    # value of another type never shares. A class of lib/ stands for a type of CPython's with an
    # equality of its own (a dict's, a deque's), which identity is not, and an exception's object
    # has rules of its own (exc_eq): cmp2 rejects what it does not compare of them, as before
    own = [t in self.classes and self.classes[t].exc == "" and not lib_file(self.classes[t].node.line, self.libdir) for t in [at, bt]]
    if own[0] and own[1]:
        return at != bt
    if not own[0] and not own[1]:
        return False
    o = bt if own[0] else at
    return o not in self.classes and o != "None" and comparison_builtin(unopt(o)) != ""

def gen_cmp_pick(self, op: str, at: str, bt: str) -> list[str]:
    # the method concrete_cmp calls for op between objects of the concrete classes at and bt, as
    # [the operand it is called on ("a" or "b"), the method, "!" if its result is inverted
    # (a != b by __eq__)]; [] where neither class has one
    right = (at in self.classes and bt in self.classes and at != bt and self.derives(bt, at)) or (at in ["int", BIG] and self.enum_intlike(bt)) or (at == "str" and self.enum_builtin(bt) == "str")
    sides = ["b", "a"] if right else ["a", "b"]
    methods = [DUNDER[REFL[op]] if op in REFL else DUNDER[op], DUNDER[op]] if right else [DUNDER[op], DUNDER[REFL[op]] if op in REFL else DUNDER[op]]
    for i in range(2):
        lt = bt if sides[i] == "b" else at
        rt = at if sides[i] == "b" else bt
        m = methods[i]
        inv = ""
        if lt in ["int", "float", "bool", BIG, "str"] and self.enum_scalar(lt, rt):
            return [sides[i], "@scalar", ""]
        if lt in self.classes:
            ms = self.classes[lt].methods
            if op == "!=" and m not in ms and "__eq__" in ms and lt not in self.nts and self.bkind(lt) == "":
                # (object's __ne__ inverts __eq__; a NamedTuple's is tuple's, which declines what
                # is no tuple)
                m = "__eq__"
                inv = "!"
            if m in ms and ms[m].synthetic and self.is_dc(ms[m].cls) and lt != rt:
                continue  # (what @dataclass writes returns NotImplemented for an object of another class)
            if m in ms and ms[m].cls == COMPLEXC and rt != COMPLEXC and (rt == "None" or rt in self.classes) and not self.enum_intlike(rt):
                continue  # (complex declines a foreign object; int-like enums compare by payload)
            if m in ms and self.enum_scalar(lt, rt) and lib_source(ms[m].node.line, self.libdir, "enum.py"):
                return [sides[i], "@scalar", ""]
            if m in ms and lib_source(ms[m].node.line, self.libdir, "enum.py") and (rt == "None" or (rt in self.classes and not self.derives(rt, ms[m].cls) and not (self.enum_intlike(ms[m].cls) and self.enum_intlike(rt)))):
                # (and so do the int and str methods of an IntEnum's and a StrEnum's members, as
                # int's and str's return it for None and for an object of a class not derived from
                # int or str: the other operand's method, else identity, decides)
                continue
            if m in ms:
                return [sides[i], m, inv]
    return []

def gen_inherit_cmp(self, op: str, a: Val, b: Val, lenient: bool = False, stage: int = 0) -> Val:
    # Compare concrete runtime types, including None. Both operands matter: Python gives
    # the right operand's reflected comparison priority when its class is a strict subtype.
    # A method that returns NotImplemented (decline) sets decl_flag's variable: the arm that
    # called it then goes on to the next stage, which tells the operands apart again and calls
    # the next method of each pair (cmp_stage), and after the last compares their identity or
    # raises TypeError, as where neither class has a method.
    # lenient (tuple search, titem_eq): a pair whose method does not take the other operand,
    # an error for ==, finds them not equal, as the search did before it dispatched on classes.
    # Each pair of the operands' alternatives (cmp_alts) is compiled as concrete_cmp compiles
    # it (cmp_widen: a template's parameter takes the operand as its static type), but pairs
    # whose code is the same (cmp_key) share one arm, and alternatives of a whose pairs share
    # arms throughout share their tests of b: subclasses that inherit one method compile to an
    # arm for each call it makes, not one for each pair of classes (#625). The arms are
    # compiled in the order of the first pair of each, a's alternatives outermost.
    if stage == 0:
        # an object of a union of classes (isinstance(x, (A, B)), a parameter's A | B): the object
        # its box holds, whose class the tests below read and whose identity is the operand's,
        # not the box's (cmp_alts)
        a = self.cmp_object(a)
        b = self.cmp_object(b)
    xs = self.cmp_alts(a)
    ys = self.cmp_alts(b)
    for side in range(2):
        o = a if side == 0 else b
        if o.t in self.classes and self.classes[o.t].exc != "":
            # (the classes but the last of an exception object, whose ExcClass its tests compare
            # with: they are made, as before #625, whether or not cmp_tags tests them all)
            for c in [x.t for x in (xs if side == 0 else ys) if x.t != "None"][:-1]:
                self.xcls[c] = True
    keys: list[str] = []
    pairs: list[list[Val]] = []
    arm_of: dict[str, int] = {}
    rows: list[list[int]] = []  # (each distinct row of arms, whose tests of b a group of a's alternatives shares)
    row_of: dict[str, int] = {}
    group: list[int] = []  # (the row of each of a's alternatives)
    for x in xs:
        row: list[int] = []
        for y in ys:
            w = self.cmp_widen(op, x, y, a.t, b.t, stage)
            # A nullable container-subclass specialization shares the actual operand
            # across its None and object alternatives, not the None alternative's literal.
            if x.t == "None" and w[0].t != "None":
                w[0] = Val(a.v, w[0].t)
            if y.t == "None" and w[1].t != "None":
                w[1] = Val(b.v, w[1].t)
            k = self.cmp_key(op, w[0], w[1], stage)
            if k not in arm_of:
                arm_of[k] = len(keys)
                keys.append(k)
                pairs.append(w)
            elif x.t != "None" and y.t != "None" and (pairs[arm_of[k]][0].t == "None" or pairs[arm_of[k]][1].t == "None"):
                # (the arm passes the operand, which is None where a None alternative's pair
                # goes there, rather than None, which it would pass to all of them)
                pairs[arm_of[k]] = w
            row.append(arm_of[k])
        s = ",".join([str(i) for i in row])
        if s not in row_of:
            row_of[s] = len(rows)
            rows.append(row)
        group.append(row_of[s])
    nxt: list[str] = []  # (where an arm whose method declined goes: the next stage, placed once)
    if len(keys) == 1:
        if lenient and keys[0].startswith("bad "):
            return Val("false" if op == "==" else "true", "bool")
        if keys[0] == "is":
            return self.ptr_cmp('==' if op == '==' else '!=', a, b)
        decl: list[bool] = []
        r = self.cmp_try(op, keys[0], pairs[0][0], pairs[0][1], stage, decl) if lenient and keys[0].startswith("call ") else self.concrete_cmp(op, pairs[0][0], pairs[0][1], stage, decl)
        if len(decl) == 0 or self.term:
            return r
        lgot = self.label()
        one = Ins("phi", "bool", "")
        nxt.append(self.label())
        self.cbr(self.mload('bool', self.decl_flag()), nxt[0], lgot)
        self.place(lgot)
        self.incoming(one, r.v, self.cur)
        lend = self.label()
        self.br(lend)
        self.place(nxt[0])
        self.mstore('bool', 'false', self.decl_flag())
        r = self.inherit_cmp(op, a, b, lenient, stage + 1)
        if not self.term:
            self.incoming(one, r.v, self.cur)
            self.br(lend)
        self.place(lend)
        return Val(self.phi(one), "bool")
    arms = [self.label() for k in keys]
    tos = [[arms[i] for i in rw] for rw in rows]
    # (where each row's tests of b start: none for a row of one arm, nor where a's alternatives
    # all share one row, which needs no test of a)
    starts = [to[0] if uniform(to) else self.label() for to in tos] if len(rows) > 1 else [""]
    end = self.label()
    ph = Ins("phi", "bool", "")
    # The tests and arms go in preorder, as each class's used to follow each other: a's test of
    # None, the row of its None alternative, the tests of a's classes, then each row (b's test of
    # None, its None alternative's arm, the tests of b's classes, its arms) and arm where first
    # reached, which LLVM lays out with fewer jumps. They compile in their first pairs' order.
    ta = [starts[g] for g in group]
    some = "-"  # (a's class tests: "-" none or done, "" none after its test of None, else their label)
    if len(rows) > 1 and xs[0].t == "None":
        some = self.cmp_null(a, xs, ta)
    elif len(rows) > 1:
        self.cmp_tags(a, xs, ta)
    done: dict[int, bool] = {}
    placed: dict[int, bool] = {}
    for xi in range(len(xs)):
        g = group[xi]
        if g not in done:
            done[g] = True
            sb = "-"  # (b's class tests, as some is a's)
            if not uniform(tos[g]):
                if len(rows) > 1:
                    self.place(starts[g])
                if ys[0].t == "None":
                    sb = self.cmp_null(b, ys, tos[g])
                else:
                    self.cmp_tags(b, ys, tos[g])
            for yi in range(len(ys)):
                i = rows[g][yi]
                if i not in placed:
                    placed[i] = True
                    self.cmp_arm(op, a, b, keys[i], pairs[i], arms[i], ph, end, lenient, stage, nxt)
                if yi == 0 and sb != "-" and sb != "":
                    self.place(sb)
                    self.cmp_tags(b, ys, tos[g])
        if xi == 0 and some != "-" and some != "":
            self.place(some)
            self.cmp_tags(a, xs, ta)
    if len(nxt) > 0:
        self.place(nxt[0])
        self.mstore('bool', 'false', self.decl_flag())
        later = self.inherit_cmp(op, a, b, lenient, stage + 1)
        if not self.term:
            self.incoming(ph, later.v, self.cur)
            self.br(end)
    self.place(end)
    if len(ph.a) == 0:
        self.unreachable()
        return Val("false", "bool")
    return Val(self.phi(ph), "bool")

def gen_class_members(self, t: str) -> list[str]:
    # the members of t, a union of classes whose objects carry a class tag (not None, nor an
    # exception's): [] for any other type
    if not is_union(t) or is_opt(t):
        return []
    ms = umembers(t)
    if len([m for m in ms if m not in self.classes or self.classes[m].tag == 0 or self.classes[m].exc != ""]) > 0:
        return []
    return ms

def gen_cmp_object(self, v: Val) -> Val:
    # operand v of inherit_cmp as the object a union of classes' box holds (class_members), read
    # as the union by an object cast (specs.CAST_KINDS: no union op may read it), which cmp_alts
    # tells apart by the object's class with member casts; v otherwise. Each member's object is
    # read where the box's tag proves the member, as union_arithmetic splits a union (a payload
    # read that no tag test proves is no typed read). The union holds None as a null box
    # (A | B | None is union[A,B]): None then, a null object, unless v is known not to be None
    ms = self.class_members(v.t)
    if len(ms) == 0:
        return v
    end = self.label()
    ph = Ins("phi", "%ptr", "")
    maybe = v.v not in self.nn
    if maybe:
        some = self.label()
        self.incoming(ph, "null", self.cur)
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, some)
        self.place(some)
    for j in range(len(ms)):
        hit = self.label()
        miss = self.label() if j + 1 < len(ms) else ""
        if miss == "":
            self.br(hit)
        else:
            self.cbr(self.utest(v, [ms[j]], False), hit, miss)
        self.place(hit)
        self.incoming(ph, self.uget(v, ms[j]).v, self.cur)
        self.br(end)
        if miss != "":
            self.place(miss)
    self.place(end)
    r = self.cast(Val(self.phi(ph), "%ptr"), v.t, "object")
    if not maybe:
        self.nn[r.v] = True
    return r

def gen_cmp_alts(self, v: Val) -> list[Val]:
    # what inherit_cmp tells operand v apart as: None where v may be None, then an object of each
    # class it may be of (cmp_kinds); v alone where it is no class's object, or one class's and
    # known not to be None. The object of a union of classes (cmp_object) is one of each class
    # its members may be of, which a member cast reads it as
    ms = self.class_members(v.t)
    if len(ms) > 0:
        alts: list[Val] = [Val("null", "None")] if v.v not in self.nn else []
        for m in ms:
            for c in self.cmp_kinds(m):
                if len([x for x in alts if x.t == c]) == 0:
                    alts.append(self.cast(v, c, "member"))
        return alts
    if v.t not in self.classes:
        return [v]
    cs = self.cmp_kinds(v.t)
    if len(cs) == 1 and v.v in self.nn:
        return [v]
    alts = [Val("null", "None")] if v.v not in self.nn else []
    for c in cs:
        alts.append(Val(v.v, c))
    return alts

def gen_cmp_widen(self, op: str, x: Val, y: Val, at: str, bt: str, stage: int = 0) -> list[Val]:
    # pair x, y of inherit_cmp's alternatives of operands of static types at and bt, as
    # concrete_cmp is to compile it: where the method it calls takes the other operand as a
    # template's parameter (other: object, or no annotation), that operand as its static type
    # rather than its class, if the pair of the receiver's class and that type (one of the
    # operand's alternatives) calls the same method. That pair compiles that instance anyway,
    # and it takes an object of any of the type's classes, so that the method is compiled once
    # for each receiver class, not once for each pair of classes (#625). Else x, y
    p = self.cmp_stage(op, x.t, y.t, stage)
    if len(p) != 3 or p[1] == "@scalar":
        return [x, y]
    lhs = x if p[0] == "a" else y
    rhs = y if p[0] == "a" else x
    st = bt if p[0] == "a" else at
    if rhs.t == "None" and self.bkind(st) != "" and self.cmp_method(lhs.t, p[1], st) != "":
        f = self.classes[lhs.t].methods[p[1]]
        q = self.cmp_stage(op, x.t, st, stage) if p[0] == "a" else self.cmp_stage(op, st, y.t, stage)
        if len(f.ptypes) == 2 and (f.ptypes[1] == "" or bparameter(self, f, 1, st)) and q == p:
            # The same method handles both None and an object of this class. A nullable
            # class parameter preserves both, including the TypeError from list(None).
            return [x, Val(rhs.v, st)] if p[0] == "a" else [Val(rhs.v, st), y]
    if rhs.t == st or rhs.t not in self.classes or st not in self.classes or not self.derives(rhs.t, st) or self.cmp_method(lhs.t, p[1], st) == "":
        return [x, y]
    f = self.classes[lhs.t].methods[p[1]]
    if len(f.ptypes) != 2 or f.ptypes[1] != "" or f.bad != "":
        return [x, y]
    q = self.cmp_stage(op, x.t, st, stage) if p[0] == "a" else self.cmp_stage(op, st, y.t, stage)
    if len(q) != 3 or q[0] != p[0] or q[1] != p[1] or q[2] != p[2]:
        return [x, y]
    return [x, Val(rhs.v, st)] if p[0] == "a" else [Val(rhs.v, st), y]

def gen_cmp_key(self, op: str, a: Val, b: Val, stage: int = 0) -> str:
    # what concrete_cmp(op, a, b) compiles, for alternatives a and b of inherit_cmp's operands:
    # pairs of one key compile to the same code, where a None alternative is the operand
    # itself. A call is told apart by its method, which operand it is called on, its
    # inversion and the types call_fn passes its arguments as: an object or None for a
    # parameter of a class it derives from as that class (coerce: the same pointer, or null),
    # else its own type, which a template's instance is compiled for. Identity ("is") is
    # that of the operands, whichever alternative each is.
    p = self.cmp_stage(op, a.t, b.t, stage)
    if len(p) == 1:
        return "never"  # (pairs that do not reach the stage share an arm, which is not reached)
    if len(p) == 0:
        if op != "==" and op != "!=":
            return f"raise {tname(a.t)} {tname(b.t)}"  # (the TypeError names both classes)
        if (a.t in self.classes or a.t == "None") and (b.t in self.classes or b.t == "None"):
            return "is"
        # (None and a value of another type that may be None: equal where it is None too, which
        # the arm of the operand's other alternatives, never equal, must not decide)
        return "none" if (a.t == "None" and self.refl_may_none(b)) or (b.t == "None" and self.refl_may_none(a)) else "not"
    lhs = a if p[0] == "a" else b
    rhs = b if p[0] == "a" else a
    if p[1] == "@scalar":
        return f"scalar {a.t} {b.t}"
    if self.cmp_method(lhs.t, p[1], rhs.t) == "":
        return f"bad {p[0]} {p[1]} {lhs.t} {rhs.t}"  # (the error names both classes)
    f = self.classes[lhs.t].methods[p[1]]
    ts: list[str] = []
    for v in [lhs, rhs]:
        t = f.ptypes[len(ts)] if len(ts) < len(f.ptypes) else ""
        ts.append(t if t in self.classes and (v.t == "None" or (v.t in self.classes and self.derives(v.t, t))) else v.t)
    return f"call {p[0]}{p[2]} {f.ll} {ts[0]} {ts[1]}"

def uniform(to: list[str]) -> bool:
    # do all of inherit_cmp's alternatives go to one label
    for t in to:
        if t != to[0]:
            return False
    return True

def gen_cmp_arm(self, op: str, a: Val, b: Val, k: str, p: list[Val], l: str, ph: Ins, end: str, lenient: bool, stage: int, nxt: list[str]) -> None:
    # arm l of inherit_cmp, for key k: what concrete_cmp compiles for pair p, and then end, where
    # phi ph takes its result ("is": the identity of the operands, which each alternative is);
    # where its method may have declined, to nxt[0], made here for the first such arm, if it did
    self.place(l)
    decl: list[bool] = []
    if lenient and k.startswith("bad "):
        r = Val("false" if op == "==" else "true", "bool")
    elif lenient and k.startswith("call "):
        r = self.cmp_try(op, k, p[0], p[1], stage, decl)
    else:
        r = self.ptr_cmp('==' if op == '==' else '!=', a, b) if k == "is" else self.concrete_cmp(op, p[0], p[1], stage, decl)
    if not self.term and len(decl) > 0:
        if len(nxt) == 0:
            nxt.append(self.label())
        lgot = self.label()
        self.cbr(self.mload('bool', self.decl_flag()), nxt[0], lgot)
        self.place(lgot)
    if not self.term:
        self.incoming(ph, r.v, self.cur)
        self.br(end)

def gen_cmp_try(self, op: str, k: str, x: Val, y: Val, stage: int = 0, decl: list[bool] | None = None) -> Val:
    # concrete_cmp(op, x, y) for a lenient comparison (tuple search, titem_eq) of pair x, y, whose
    # key k calls a method: an attempt (Gen.xtry), as a dynamic value's comparison method's call
    # is (dynamic.py), since the search compiles a call for each pair of classes its operands may
    # be of, which the program may never compare. Where that call does not compile (a template's
    # instance whose body cannot take the operand, or a function of an imported module it is the
    # first to call), the program is compiled again with the method declining the pair, as one
    # that does not take the operand does (cmp_arm): the search rejects no program it compiled
    # before it dispatched on classes (#409)
    attempt = "search " + " ".join(k.split(" ")[2:])  # (the instance: whichever operand it is called on)
    if self.is_declined(attempt):
        return Val("false" if op == "==" else "true", "bool")
    previous = self.xtry
    self.xtry = attempt
    n = len(self.called)
    r = self.concrete_cmp(op, x, y, stage, decl)
    if len(self.called) > n:
        # (the functions of imported modules it is the first to call, the last keys of called, are
        # compiled inside the attempt, as dyn_prepare_factory compiles them: later, an error in
        # one would reject the program)
        fr = self.save()
        while len(self.called) > n:
            fresh = list(self.called)[n:]
            n = len(self.called)
            for ll in fresh:
                if ll in self.lazy and ll not in self.compiled and not self.lazy[ll].generic:
                    self.function(self.lazy[ll], self.lazy[ll].node.kids[2].kids)
        self.restore(fr)
    self.xtry = previous
    return r

def gen_cmp_rest(self, v: Val, alts: list[Val], to: list[str]) -> str:
    # where none of the tests of operand v's classes matches (cmp_tags): the target the most of
    # its classes share (where targets tie, the last class's), and for an exception object the
    # last class's, as before #625: its ExcClass need not be made
    first = 1 if alts[0].t == "None" else 0
    rest = to[len(to) - 1]
    if v.t not in self.classes or self.classes[v.t].exc == "":  # (a union of classes' object: cmp_object)
        n: dict[str, int] = {}
        for j in range(first, len(to)):
            n[to[j]] = n[to[j]] + 1 if to[j] in n else 1
        for j in range(first, len(to)):
            if n[to[j]] > n[rest]:
                rest = to[j]
    return rest

def gen_cmp_null(self, v: Val, alts: list[Val], to: list[str]) -> str:
    # the test of whether operand v, whose first alternative is None (cmp_alts), is None: to
    # to[0] if so; else to cmp_rest's target where its classes need no test, and then "", or to
    # the label it returns, which the caller places for cmp_tags
    rest = self.cmp_rest(v, alts, to)
    tags = len([j for j in range(1, len(to)) if to[j] != rest]) > 0
    some = self.label() if tags else rest
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, to[0], some)
    return some if tags else ""

def gen_cmp_tags(self, v: Val, alts: list[Val], to: list[str]) -> None:
    # go to to[i] where operand v, an object, is of alternative i's class (cmp_alts): by a switch
    # on its class's tag, an int, or for an exception object by tests of its ExcClass pointer,
    # which no switch takes; else to cmp_rest's target, which LLVM need not test either
    first = 1 if alts[0].t == "None" else 0
    rest = self.cmp_rest(v, alts, to)
    tested = [j for j in range(first, len(to)) if to[j] != rest]
    if len(tested) == 0:
        self.br(rest)
        return
    xc = v.t in self.classes and self.classes[v.t].exc != ""  # (a union of classes' object has a tag: cmp_object)
    tag = self.mload('%ptr' if xc else 'int', v.v)
    if not xc:
        self.switch(Val(tag, "int"), [str(self.classes[alts[j].t].tag) for j in tested], [to[j] for j in tested], rest)
        return
    for i in range(len(tested)):
        c = alts[tested[i]].t
        # (an exception object's first field is its class's ExcClass, made for the test)
        self.xcls[c] = True
        hit = self.scalar_cmp('eq', Val(tag, '%ptr'), Val(f"@x.{c}", '%ptr'))
        nxt = self.label() if i + 1 < len(tested) else rest
        self.cbr(hit, to[tested[i]], nxt)
        if i + 1 < len(tested):
            self.place(nxt)

def gen_concrete_cmp(self, op: str, a: Val, b: Val, stage: int = 0, decl: list[bool] | None = None) -> Val:
    # Both objects now have known, non-null concrete classes. The method of the stage is called
    # (cmp_stage). One that may return NotImplemented (may_decline) is called with decl_flag's
    # variable cleared, and decl takes True unless the instance compiled for these operands has
    # no such return: the caller then reads the variable, and goes on to the next stage where it
    # is set. Its other operand, an object here, is known not to be None where the method takes
    # it as a template's parameter (the pair has its own arm then: cmp_key), which decides the
    # method's isinstance() test of it at compile time.
    p = self.cmp_stage(op, a.t, b.t, stage)
    if len(p) == 1:
        self.raise_("RuntimeError", self.sconst("internal error: a comparison went on after a method that does not return NotImplemented"))
        return Val("false", "bool")
    if len(p) > 0:
        lhs = a if p[0] == "a" else b
        rhs = b if p[0] == "a" else a
        m = p[1]
        if m == "@scalar":
            # Concrete enum arms exclude None before reading their immutable
            # scalar fields. Reuse exact number or string comparison of the payloads.
            ak = self.enum_builtin(a.t)
            bk = self.enum_builtin(b.t)
            x = self.mem_load(Val(self.fgep(a, self.classes[a.t].fpos[" enum " + ak]), "&" + ak)) if ak != "" else a
            y = self.mem_load(Val(self.fgep(b, self.classes[b.t].fpos[" enum " + bk]), "&" + bk)) if bk != "" else b
            return self.cmp2(op, x, y)
        if lhs.t == COMPLEXC and self.enum_intlike(rhs.t) and op in ["==", "!="]:
            # An enum's own comparison may decline before complex accepts its int
            # payload. These concrete pairs exclude None before reading that field;
            # the library method cannot use isinstance(enum_member, int) here.
            value = self.mem_load(Val(self.fgep(rhs, self.classes[rhs.t].fpos[" enum int"]), "&int"))
            return self.complex_cmp(op, lhs, value)
        if self.cmp_method(lhs.t, m, rhs.t) == "":
            why = f"{m}() of {shown(lhs.t)} cannot compare an operand of type {typestr(rhs.t)}"
            if not self.lenient or not self.curfn.ll.startswith("@o."):
                self.err(why)
            # (in obj_helpers' bodies, which compile every ordering of a class that a descriptor
            # compares, it raises where it runs; desc rejects the operations that run it)
            self.raise_("TypeError", self.sconst(why))
            return Val("false", "bool")
        f = self.classes[lhs.t].methods[m]
        if not self.may_decline(f):
            r = self.coerce(self.call_fn(f, [lhs, rhs], [], direct=True), "bool")
            return Val(self.scalar('xor', [Val(r.v, 'bool'), Val('true', 'bool')]), "bool") if p[2] == "!" else r
        known = rhs.t in self.classes and rhs.v not in self.nn and len(f.ptypes) == 2 and f.ptypes[1] == ""
        if known:
            self.nn[rhs.v] = True
        arg = rhs
        if rhs.t == "None" and len(f.ptypes) == 2 and f.ptypes[1] == "" and not self.dispatches(f, f.params[1]):
            # (None, to a template's parameter that the method does not test, with isinstance()
            # or "is None", which None decides at compile time: as an object of the receiver's
            # class that is None, whose attribute reads raise AttributeError where they run, as
            # where the operand's class has no subclass and no method declines. An except
            # clause may catch it, and return NotImplemented)
            arg = Val("null", lhs.t)
        unread: list[bool] = []
        r = self.declining_call(f, lhs, arg, True, decl if decl is not None else unread)
        if known:
            self.nn.pop(rhs.v, False)
        return Val(self.scalar('xor', [Val(r.v, 'bool'), Val('true', 'bool')]), "bool") if p[2] == "!" else r
    if op == "==" or op == "!=":
        # object.__eq__ declines, then Python falls back to object identity.
        if (a.t in self.classes or a.t == "None") and (b.t in self.classes or b.t == "None"):
            return self.ptr_cmp('==' if op == '==' else '!=', a, b)
        for side in range(2):
            x = a if side == 0 else b
            y = b if side == 0 else a
            if x.t == "None" and self.refl_may_none(y):
                # (None and a value of another type that may be None, a str | None: equal
                # where that value is None too)
                return self.ptr_cmp('==' if op == '==' else '!=', y, Val("null", "None"))
        return Val("false" if op == "==" else "true", "bool")
    self.raise_("TypeError", self.sconst(f"'{op}' not supported between instances of '{tname(a.t)}' and '{tname(b.t)}'"))
    return Val("false", "bool")

def gen_member_item(self, item: Val, a: Val, found: str, ph: Ins) -> None:
    # CPython's test of one item in x in s: item is x or item == x, going to found (ph true)
    # if so, else on in the block placed next, as a tuple's item is tested (titem_eq)
    self.titem_eq(item, a, found, ph, "true")

def gen_iter_in(self, op: str, a: Val, it: Val) -> Val:
    # x in o of an object whose __iter__ returns iterator object it: its items, from __next__,
    # each tested as a tuple's are (member_item), until the first that matches; the rest stay
    # in the iterator
    found = self.label()
    ph = Ins("phi", "bool", "")
    c = self.stop_catch()
    lc = self.label()
    none = self.label()
    self.fn.loops.append(Loop("while", lc, lc, lc, none))
    self.place(lc)
    item = self.next_in(it, c)
    self.place(self.label())
    self.member_item(item, a, found, ph)
    self.br(lc)
    self.stop_landing(c, none)
    self.place(none)
    self.incoming(ph, "false", self.cur)
    self.br(found)
    self.place(found)
    r = self.phi(ph)
    return Val(r if op == "in" else self.scalar('xor', [Val(r, 'bool'), Val('true', 'bool')]), "bool")

def gen_inherit_contains(self, op: str, a: Val, b: Val) -> Val:
    # Membership chooses __contains__ before the iterator fallback on the concrete class.
    # A subclass can add __contains__ even when its base already supplies __iter__.
    self.notnone(b, "TypeError: argument of type 'NoneType' is not iterable")
    cs = [c for c in self.classes.values() if c.tag != 0 and self.derives(c.name, b.t)]
    tag = self.mload('int', b.v) if len(cs) > 1 else ""
    end = self.label()
    ph = Ins("phi", "bool", "")
    for i in range(len(cs)):
        ci = cs[i]
        nxt = self.label() if i + 1 < len(cs) else ""
        if nxt != "":
            arm = self.label()
            self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(ci.tag), "int")).v, arm, nxt)
            self.place(arm)
        obj = Val(b.v, ci.name)
        result = Val("false", "bool")
        if "__contains__" in ci.methods:
            hit = self.truth(self.call_fn(ci.methods["__contains__"], [obj, a], [], direct=True))
            result = Val(hit if op == "in" else self.scalar('xor', [Val(hit, 'bool'), Val('true', 'bool')]), "bool")
        elif "__iter__" in ci.methods or "__getitem__" in ci.methods:
            items = self.obj_iterator(obj, "TypeError: argument of type 'NoneType' is not iterable", f"argument of type '{own_name(ci.name)}' is not iterable")
            if is_gen(items.t):
                hit = self.gen_contains(a, items).v  # (an __iter__ that yields)
                result = Val(hit if op == "in" else self.scalar('xor', [Val(hit, 'bool'), Val('true', 'bool')]), "bool")
            else:
                result = self.cmp2(op, a, items) if is_list(items.t) else self.iter_in(op, a, items)
        else:
            self.raise_("TypeError", self.sconst(f"argument of type '{own_name(ci.name)}' is not iterable"))
        if not self.term:
            self.incoming(ph, result.v, self.cur)
            self.br(end)
        if nxt != "":
            self.place(nxt)
    self.place(end)
    if len(ph.a) == 0:
        self.unreachable()
        return Val("false", "bool")
    return Val(self.phi(ph), "bool")

def gen_isnull(self, v: Val) -> str:
    # i1: is v None at run time
    if v.t == "None":
        return "true"
    if (v.t in self.classes and v.v not in self.nn) or is_opt(v.t) or (is_union(v.t) and self.optional(v.t) == v.t and v.v not in self.nn):
        return self.ptr_cmp('==', v, Val('null', 'None')).v
    return "false"

def gen_richcmp(self, op: str, a: Val, b: Val) -> Val:
    # a < b for objects, as CPython does it: a.__lt__(b) if a defines it, else the reflected
    # b.__gt__(a), else TypeError naming both run-time types (None defines neither)
    fw = self.cmp_method(a.t, DUNDER[op], b.t)
    rf = self.cmp_method(b.t, DUNDER[REFL[op]], a.t)
    if fw == "" and rf == "" and not self.lenient and a.t in self.classes and DUNDER[op] in self.classes[a.t].methods:
        self.err(f"{DUNDER[op]}() of {shown(a.t)} takes a {typestr(self.classes[a.t].methods[DUNDER[op]].ptypes[1])}, not a {typestr(b.t)}")
    # a NamedTuple without the method compares as the tuple of its fields (see ntop): b's
    # reflected method runs only where a is None
    nt = fw == "" and (a.t in self.nts or b.t in self.nts) and (a.t in self.nts or is_tuple(a.t)) and (b.t in self.nts or is_tuple(b.t))
    if fw == "" and rf == "" and not self.lenient and not nt:
        self.err(f"'{op}' not supported between instances of '{tname(a.t)}' and '{tname(b.t)}'")
    if fw != "" and a.v in self.nn:
        return self.call_fn(self.classes[a.t].methods[fw], [a, b], [])
    lend = self.label()
    ph = Ins("phi", "bool", "")
    if nt:
        lcall = self.label()
        lnone = self.label()
        self.cbr(self.scalar('or', [Val(self.isnull(a), 'bool'), Val(self.isnull(b), 'bool')]), lnone, lcall)
        self.place(lcall)
        r = self.cmp2(op, self.ntup(a, True), self.ntup(b, True))
        self.incoming(ph, r.v, self.cur)
        self.br(lend)
        self.place(lnone)
    if fw != "":
        lcall = self.label()
        lnone = self.label()
        self.cbr(self.isnull(a), lnone, lcall)
        self.place(lcall)
        r = self.call_fn(self.classes[a.t].methods[fw], [a, b], [])
        self.incoming(ph, r.v, self.cur)
        self.br(lend)
        self.place(lnone)
    if rf != "" and not (self.classes[b.t].methods[rf].synthetic and self.is_dc(self.classes[b.t].methods[rf].cls)):
        # (what @dataclass writes returns NotImplemented for None, here a, as for an object of
        # another class)
        lcall = self.label()
        lerr = self.label()
        self.cbr(self.isnull(b), lerr, lcall)
        self.place(lcall)
        r = self.call_fn(self.classes[b.t].methods[rf], [b, a], [])
        self.incoming(ph, r.v, self.cur)
        self.br(lend)
        self.place(lerr)
    an = self.isnull(a)
    bn = self.isnull(b)
    ms: list[str] = []
    for x in ["NoneType", tname(unopt(a.t))]:
        for y in ["NoneType", tname(unopt(b.t))]:
            ms.append(self.sconst(f"'{op}' not supported between instances of '{x}' and '{y}'"))
    mn = self.select(bn, Val(ms[0], "str"), Val(ms[1], "str"))
    mf = self.select(bn, Val(ms[2], "str"), Val(ms[3], "str"))
    self.raise_("TypeError", self.select(an, Val(mn, "str"), Val(mf, "str")))
    self.place(lend)
    if len(ph.a) == 0:
        return Val("false", "bool")
    return Val(self.phi(ph), "bool")

def gen_eqcall(self, f: FnInfo, iseq: bool, a: Val, b: Val) -> Val:
    # a == b via __eq__ (or != via __ne__). With None on the left CPython falls back to
    # b's reflected method, or to identity when both are None.
    if a.v in self.nn:
        return self.call_fn(f, [a, b], [])
    same = "true" if iseq else "false"
    lnull = self.label()
    lcall = self.label()
    lend = self.label()
    ph = Ins("phi", "bool", "")
    self.cbr(self.ptr_cmp('==', a, Val('null', 'None')).v, lnull, lcall)
    self.place(lnull)
    if b.t == a.t:
        lboth = self.label()
        lrefl = self.label()
        self.cbr(self.ptr_cmp('==', b, Val('null', 'None')).v, lboth, lrefl)
        self.place(lboth)
        self.incoming(ph, same, lboth)
        self.br(lend)
        self.place(lrefl)
        r = self.call_fn(f, [b, a], [])
        self.incoming(ph, r.v, self.cur)
    elif b.t in self.classes and b.v not in self.nn:
        # An object of another class may also be None; compare the two null values
        # by identity without calling either class's method.
        eqn = self.ptr_cmp('==' if iseq else '!=', b, Val('null', 'None'))
        self.incoming(ph, eqn.v, self.cur)
    else:
        # None == None is True; None == <anything else> is False
        self.incoming(ph, same if b.t == "None" else ("false" if iseq else "true"), lnull)
    self.br(lend)
    self.place(lcall)
    r = self.call_fn(f, [a, b], [])
    self.incoming(ph, r.v, self.cur)
    self.br(lend)
    self.place(lend)
    return Val(self.phi(ph), "bool")

LOW32_NODES = 256  # the nodes of a masked expression that gen_low32_tree looks at


def wraps(e: Node) -> bool:
    # an int tree whose result's low 64 bits depend only on its operands' low 64 bits: +, -, * and
    # << (by an exact count), which wrapping 64-bit arithmetic gets right in those bits, under &, |
    # and ^ (see gen_masked)
    if e.kind != "binop":
        return False
    if e.s == "+" or e.s == "-" or e.s == "*" or e.s == "<<":
        return True
    return (e.s == "&" or e.s == "|" or e.s == "^") and (wraps(e.kids[0]) or wraps(e.kids[1]))


def gen_low32_const(self, e: Node) -> str:
    # the value of e where it is an int constant from 0 to 2**32 - 1, a literal or the read of a
    # module's int constant (moduleints: gen_read gives the literal after its checks), else ""
    s = ""
    if e.kind == "int":
        s = e.s
    elif e.kind == "name":
        self.gtype(e.s)
        if e.s in self.intglobals and self.globread(e.s) and self.gtypes.get(e.s, "") == "int":
            s = self.intglobals[e.s]
    return s if s.isdigit() and len(s) <= 10 and int(s) <= 4294967295 else ""


def gen_low32_tree(self, e: Node, room: list[int]) -> bool:
    # can gen_low32 compute the low 32 bits of e: int literals, the reads that cannot fail of int
    # variables and the reads of modules' int constants, under +, -, *, &, | and ^ (whose low 32
    # bits are those of their operands' low 32 bits), << by a literal count below 32 (the same),
    # and >> by a literal count below 64 of such a variable. room[0] bounds the nodes looked at:
    # the test is made at each & that masks, of every depth
    room[0] -= 1
    if room[0] < 0:
        return False
    if e.kind == "int":
        return e.s.isdigit() and int_fits(e.s)
    if e.kind == "name":
        return self.static_type(e) == "int" or self.low32_const(e) != ""
    if e.kind != "binop":
        return False
    if e.s == "<<" or e.s == ">>":
        c = e.kids[1]
        if c.kind != "int" or not c.s.isdigit() or len(c.s) > 2 or int(c.s) > (31 if e.s == "<<" else 63):
            return False
        if e.s == ">>":
            return e.kids[0].kind == "name" and self.static_type(e.kids[0]) == "int"
        return self.low32_tree(e.kids[0], room)
    if e.s in CHECKED or e.s in IOPS:
        return self.low32_tree(e.kids[0], room) and self.low32_tree(e.kids[1], room)
    return False


def gen_low32(self, e: Node) -> Val:
    # the low 32 bits of int expression e (low32_tree), an %i32, its operands read in order: a
    # variable's truncated, and x >> c's those of the 64-bit shift. Of a rotation written
    # (x << c) | (x >> (32 - c)) LLVM then makes one of x's low 32 bits where it sees that x is
    # below 2**32, as a masked value is: of the 64-bit shifts it does not, in a sum
    if e.kind == "int":
        return Val(str(int(e.s) % 4294967296), "%i32")
    if e.kind == "name":
        return Val(self.scalar_cast("trunc", Val(self.expr(e, "int").v, "int"), "%i32"), "%i32")
    if e.s == ">>":
        x = Val(self.expr(e.kids[0], "int").v, "int")
        return Val(self.scalar_cast("trunc", Val(self.scalar("ashr", [x, Val(e.kids[1].s, "int")]), "int"), "%i32"), "%i32")
    a = self.low32(e.kids[0])
    if e.s == "<<":
        return Val(self.scalar("shl", [a, Val(e.kids[1].s, "%i32")]), "%i32")
    b = self.low32(e.kids[1])
    return Val(self.scalar(IOPS[e.s] if e.s in IOPS else "add" if e.s == "+" else "sub" if e.s == "-" else "mul", [a, b]), "%i32")


def gen_wflag(self, op: str, a: Val, b: Val) -> Val:
    # a op b ("or", "and") of two i1 flags of gen_wexpr, with the constants false and true folded
    if op == "or":
        if a.v == "false" or b.v == "true":
            return b
        if b.v == "false" or a.v == "true":
            return a
    else:
        if a.v == "false" or b.v == "true":
            return a
        if b.v == "false" or a.v == "true":
            return b
    return Val(self.scalar(op, [Val(a.v, "bool"), Val(b.v, "bool")]), "bool")


def gen_masked(self, n: Node, want: str, resultsoft: bool) -> Val:
    # x & y where a side wraps (#125): that side is computed in wrapping 64-bit arithmetic, which
    # keeps the exact result's low 64 bits, with a flag for "a step overflowed". x & y needs no
    # other bits where the other side is exact and not negative, so CPython's result fits and is
    # the low bits'. Otherwise a step's overflow raises OverflowError, as it does in checked
    # arithmetic, but after the whole expression has been evaluated.
    if not dynamic_program() and (self.low32_const(n.kids[0]) != "" or self.low32_const(n.kids[1]) != "") and self.low32_tree(n, [LOW32_NODES]):
        # masked to 32 bits or fewer by a constant, of ints alone: the result is its sides' low 32
        # bits' (no step's overflow can raise, the mask being exact and not negative), computed
        # as 32-bit values
        return Val(self.scalar_cast("zext", self.low32(n), "int"), "int")
    ka: list[str] = []
    a = self.wexpr(n.kids[0], want, resultsoft, "&", ka)
    x = a[0]
    if len(ka) > 0:
        # (a side kept as a scalar where the result is wanted as a union: left_operand)
        kb: list[str] = []
        b = self.wexpr(n.kids[1], ka[0], resultsoft, "&", kb)
        xy = operand_pair(self, "&", x, ka[0], b[0], kb[0] if len(kb) > 0 else "")
        x = xy[0]
        y = xy[1]
    else:
        b = self.wexpr(n.kids[1], x.t, resultsoft)
        y = b[0]
    if x.t != "int" or y.t != "int" or x.v == "undef" or y.v == "undef":
        bad = self.wflag("or", a[1], b[1])
        if bad.v != "false":
            self.guard(bad.v, "OverflowError: integer result does not fit in 64 bits")
        return self.arith("&", x, y)
    if dynamic_program() and x.lit and y.lit and folded_int("&", x.v, y.v) != "":
        return self.arith("&", x, y)  # (folded, as in gen_wexpr)
    # inexact where both sides are, or one side is and the other is negative (a literal's sign is
    # known; another's is tested only where the other side can be inexact)
    bad = Val("false", "bool")
    if a[1].v != "false":
        yneg = Val("true" if y.v.startswith("-") else "false", "bool")
        if not y.lit:
            yneg = Val(self.scalar_cmp("slt", Val(y.v, "int"), Val("0", "int")), "bool")
        bad = self.wflag("and", a[1], self.wflag("or", b[1], yneg))
    if b[1].v != "false":
        xneg = Val("true" if x.v.startswith("-") else "false", "bool")
        if not x.lit:
            xneg = Val(self.scalar_cmp("slt", Val(x.v, "int"), Val("0", "int")), "bool")
        bad = self.wflag("or", bad, self.wflag("and", b[1], xneg))
    if bad.v != "false":
        self.guard(bad.v, "OverflowError: integer result does not fit in 64 bits")
    return Val(self.scalar("and", [Val(x.v, "int"), Val(y.v, "int")]), "int")


def gen_wexpr(self, e: Node, want: str, resultsoft: bool, op: str = "", kept: list[str] | None = None) -> list[Val]:
    # [value, flag] of int expression e in wrapping 64-bit arithmetic where wraps(e) (see
    # gen_masked): flag is false or an i1 that is true where the value holds only the exact
    # result's low 64 bits. Operands are evaluated in order, as gen_expr's binop does, and are
    # its operands: with kept, e is operator op's, and one that does not wrap is left_operand's
    # where op's may be (operand_held)
    if not wraps(e):
        if kept is not None and operand_held(self, op, want):
            return [left_operand(self, e, want, resultsoft, kept), Val("false", "bool")]
        return [self.expr(e, want, resultsoft=resultsoft), Val("false", "bool")]
    ka: list[str] = []
    a = self.wexpr(e.kids[0], want, resultsoft, e.s, ka)
    x = a[0]
    if len(ka) > 0:
        kb: list[str] = []
        if e.s == "<<":
            b = [left_operand(self, e.kids[1], ka[0], resultsoft, kb), Val("false", "bool")]
        else:
            b = self.wexpr(e.kids[1], ka[0], resultsoft, e.s, kb)
        xy = operand_pair(self, e.s, x, ka[0], b[0], kb[0] if len(kb) > 0 else "")
        x = xy[0]
        y = xy[1]
    else:
        # (a shift's count in checked arithmetic: the low bits of x << n depend on all of n)
        b = [self.expr(e.kids[1], x.t, resultsoft=resultsoft), Val("false", "bool")] if e.s == "<<" else self.wexpr(e.kids[1], x.t, resultsoft)
        y = b[0]
    flag = self.wflag("or", a[1], b[1])
    if x.t != "int" or y.t != "int" or x.v == "undef" or y.v == "undef":
        # not two ints (bools, objects, unions): their operator, after any overflow so far
        if flag.v != "false":
            self.guard(flag.v, "OverflowError: integer result does not fit in 64 bits")
        return [self.arith(e.s, x, y), Val("false", "bool")]
    if dynamic_program() and x.lit and y.lit and folded_int(e.s, x.v, y.v) != "":
        # literals that fold within 64 bits: gen_arith folds them in a Dynamic Any program, where
        # the result shares its literal's constant box (999 + 1 is 1000)
        return [self.arith(e.s, x, y), flag]
    x = Val(x.v, "int")
    y = Val(y.v, "int")
    if e.s in CHECKED:
        r = self.checked(e.s, x.v, y.v)
        return [Val(r[0], "int"), self.wflag("or", flag, Val(r[1], "bool"))]
    if e.s == "<<":
        # as pys_shl: a negative count raises at once; a count of 64 or more leaves 0, exact only
        # for 0; a smaller one is exact where shifting back gives x
        if b[0].lit and int(y.v) > 63:
            return [Val("0", "int"), self.wflag("or", flag, Val(self.scalar_cmp("ne", x, Val("0", "int")), "bool"))]
        if b[0].lit and int(y.v) >= 0:
            # (a literal count below 64: only its lost bits are checked)
            sh = Val(self.scalar("shl", [x, y]), "int")
            lost = self.scalar_cmp("ne", Val(self.scalar("ashr", [sh, y]), "int"), x)
            return [sh, self.wflag("or", flag, Val(lost, "bool"))]
        self.guard(self.scalar_cmp("slt", y, Val("0", "int")), "ValueError: negative shift count")
        big = self.scalar_cmp("ugt", y, Val("63", "int"))
        c = Val(self.scalar("and", [y, Val("63", "int")]), "int")
        sh = Val(self.scalar("shl", [x, c]), "int")
        lost = self.scalar_cmp("ne", Val(self.scalar("ashr", [sh, c]), "int"), x)
        nonzero = self.scalar_cmp("ne", x, Val("0", "int"))
        inexact = Val(self.select(big, Val(nonzero, "bool"), Val(lost, "bool")), "bool")
        return [Val(self.select(big, Val("0", "int"), sh), "int"), self.wflag("or", flag, inexact)]
    return [Val(self.scalar(IOPS[e.s], [x, y]), "int"), flag]


def fresh_arith(self, op: str, want: str, resultsoft: bool, a: Val, b: Val) -> Val:
    # a op b, where a new list (two lists' concatenation, a list's repetition) or dict (two dicts'
    # union) that flows into Any storage holds the boxes of its items, as a display there does
    r = self.arith(op, a, b)
    if want == "dyn" and not resultsoft and ((op == "+" and is_list(a.t) and is_list(b.t)) or (op == "*" and (is_list(a.t) or is_list(b.t))) or (op == "|" and is_dict(a.t) and is_dict(b.t))):
        return self.dyn_fresh_items(r)
    return r

def mod_identity(self, x: Val, m: Val, r: Val) -> Val:
    # x % m of ints (divmod()'s remainder too), r its value: CPython's remainder is x itself where
    # runtime.py's int_mod_keeps holds (|x| below |m| with its low 30 or 60 bits cleared, compared
    # unsigned, x taken of m's sign). Where x carries its object, the result is the conditional of
    # x and r, whose identity joins x's with a new number's, as abs()'s does (a constant m of one
    # digit, as most are, never keeps x). Where it keeps x, r is x's value: that arm reads r with
    # x's identity, not x, which may be a union's payload whose tag proof stops at the join
    if not self.idhere() or (x.idfrom == "" and x.idslot == "" and not x.lit):
        return r
    if m.v.lstrip("-").isdigit() and -(1 << 30) < int(m.v) < (1 << 30):
        return r
    zero = Val("0", "int")
    neg = self.num_cmp("<", m, zero).v
    ux = Val(self.select(neg, Val(self.scalar("sub", [zero, Val(x.v, "int")]), "int"), Val(x.v, "int")), "int")
    um = Val(self.select(neg, Val(self.scalar("sub", [zero, Val(m.v, "int")]), "int"), Val(m.v, "int")), "int")
    low = self.select(self.int_ucmp(">", um, Val(str((1 << 60) - 1), "int")).v, Val(str(-(1 << 60)), "int"), Val(str(-(1 << 30)), "int"))
    keeps = self.int_ucmp("<", ux, Val(self.scalar("and", [um, Val(low, "int")]), "int"))
    same = x if x.lit else Val(r.v, r.t).identity(x)
    return self.ifexp(mk("ifexp", "", self.line, [self.vnode(keeps), self.vnode(same), self.vnode(r)]), r.t)


def gen_arith(self, op: str, a: Val, b: Val, shown: str = "") -> Val:
    if a.t == EMPTYFS or b.t == EMPTYFS:
        ab = self.emptyfs_pair(a, b)
        a = ab[0]
        b = ab[1]
    if self.curfn.cmpops:
        if self.term and (a.v == "undef" or b.v == "undef"):
            return Val("undef", "int")
        error = comparison_invalid(op, a.t, b.t, shown)
        if error != "" and a.infer_from == "" and b.infer_from == "":
            self.raise_("TypeError", self.sconst(error))
            return Val("undef", "int")
    if len(self.bsubn) > 0 and (op in ["+", "*", "|"] or (op in ["&", "-", "^"] and (bset(self.bkind(a.t)) or bset(self.bkind(b.t))))):
        # Only this operator's forward or reflected method can replace builtin dispatch.
        # When calling a user method, keep its existing argument representations. (A set's
        # &, - and ^ as its |: builtin_bases.py)
        m = DUNDER[op]
        custom = (a.t in self.classes and m in self.classes[a.t].methods) or (a.t != b.t and b.t in self.classes and "__r" + m[2:] in self.classes[b.t].methods)
        own = (BARITH if op in ["+", "*", "|"] else BSETARITH) if custom else []
        a = self.bdecay(a, own)
        b = self.bdecay(b, own)
    if a.t == "int" and b.t == "int" and a.lit and b.lit and dynamic_program():
        folded = folded_int(op, a.v, b.v)
        if folded != "":
            v = Val(folded, "int")
            v.lit = True
            return v
    if a.t == "dyn" or b.t == "dyn":
        return self.dyn_arith(op, a, b, shown == op + "=")  # (a dynamic value's, in place where shown is op=: dynamic.py)
    if (a.t == COMPLEXC or b.t == COMPLEXC) and all(t == COMPLEXC or t in ["int", "float", "bool", BIG] for t in [a.t, b.t]):
        return self.complex_arith(op, a, b, shown)
    if a.t == BIG or b.t == BIG or ((a.t == "int" or a.t == "bool") and (b.t == "int" or b.t == "bool") and self.int_policy(self.line)):
        pr = self.big_binop(op, a, b, shown)  # (promoting ints: bigints.py)
        if pr.t != "":
            return pr
    if is_union(unopt(a.t)) or is_union(unopt(b.t)):
        return self.unumeric(op, a, b, shown, False)
    du = self.dunder(op, a, b, shown)
    if du.t != "":
        return du
    if is_opt(a.t) or is_opt(b.t):
        self.none_operands(op, a, b, shown)
        return self.arith(op, self.deref(a) if is_opt(a.t) else a, self.deref(b) if is_opt(b.t) else b, shown)
    if a.t == "bool" and b.t == "bool" and (op == "&" or op == "|" or op == "^"):
        return Val(self.scalar(IOPS[op], [Val(a.v, 'bool'), Val(b.v, 'bool')]), "bool")
    if is_set(a.t) and is_set(b.t) and (op == "|" or op == "&" or op == "-" or op == "^"):
        return self.setop(op, a, b)
    a = self.as_int(a)
    b = self.as_int(b)
    if a.t == "int" and b.t == "int" and op == "/":
        return Val(self.rt("pys_idiv", "double", [f"i64 {a.v}", f"i64 {b.v}"]), "float")
    if a.t == "int" and b.t == "int" and op != "/":
        if op in CHECKED:
            return Val(self.iop(op, a.v, b.v), "int")
        if op in IOPS:
            return Val(self.scalar(IOPS[op], [Val(a.v, 'int'), Val(b.v, 'int')]), "int")
        if self.rtmode and self.curfn.unchecked and (op == "<<" or op == ">>"):
            # (runtime mode's @_rt.unchecked: by the count modulo 64, the right shift an arithmetic one)
            return Val(self.scalar("shl" if op == "<<" else "ashr", [Val(a.v, "int"), Val(self.scalar("and", [Val(b.v, "int"), Val("63", "int")]), "int")]), "int")
        if op in IRT:
            irem = Val(self.rt(IRT[op], "i64", [f"i64 {a.v}", f"i64 {b.v}"]), "int")
            return mod_identity(self, a, b, irem) if op == "%" else irem
    if (a.t == "int" or a.t == "float") and (b.t == "int" or b.t == "float"):
        x = self.as_float(a)
        y = self.as_float(b)
        if op in FOPS:
            return Val(self.scalar(FOPS[op], [Val(x.v, 'float'), Val(y.v, 'float')]), "float")
        if op in FRT:
            return Val(self.rt(FRT[op], "double", [f"double {x.v}", f"double {y.v}"]), "float")
    seq = a.t == "str" or a.t == "bytes" or is_list(a.t)
    if op == "+" and seq and a.t == b.t:
        return Val(self.rt("pys_str_add" if a.t == "str" else "pys_bytes_add" if a.t == "bytes" else "pys_list_add", "ptr", [f"ptr {a.v}", f"ptr {b.v}"], t=a.t if is_list(a.t) else ""), a.t)
    lw = self.wider(a.t, b.t) if op == "+" and is_list(a.t) and is_list(b.t) else ""
    if lw != "" and self.widens_items(a.t, lw) and self.widens_items(b.t, lw):
        return Val(self.rt("pys_list_add", "ptr", [f"ptr {a.v}", f"ptr {b.v}"], t=lw), lw)  # (a new list of the items of both)
    if op == "*" and seq and b.t == "int":
        return Val(self.rt("pys_str_mul" if a.t == "str" else "pys_bytes_mul" if a.t == "bytes" else "pys_list_mul", "ptr", [f"ptr {a.v}", f"i64 {b.v}"]), a.t)
    if op == "*" and seq and b.t in self.classes and "__index__" in self.classes[b.t].methods:
        # seq * o: the sequence asks the object for its __index__(), both operands evaluated
        return self.arith(op, a, self.index_of(b, "TypeError: can't multiply sequence by non-int of type 'NoneType'"), shown)
    if op == "*" and (b.t == "str" or b.t == "bytes" or is_list(b.t)) and a.t in self.classes and "__index__" in self.classes[a.t].methods:
        # o * seq, where o's class has no __mul__ that takes it: the sequence's reflected method
        return self.arith(op, b, self.index_of(a, "TypeError: can't multiply sequence by non-int of type 'NoneType'"), shown)
    if op == "+" and is_tuple(a.t) and is_tuple(b.t):
        return self.tuple_([self.tget(a, i) for i in range(len(targs(a.t)))] + [self.tget(b, i) for i in range(len(targs(b.t)))])
    if op == "+" and (is_vtuple(a.t) or is_vtuple(b.t)) and (is_vtuple(a.t) or is_tuple(a.t)) and (is_vtuple(b.t) or is_tuple(b.t)):
        # a + b of runtime-length tuples, or of one and a fixed tuple, whose items it takes: a new
        # tuple of the items of both (pys_vtuple_concat), of one item type
        t = a.t if is_vtuple(a.t) else b.t
        if is_vtuple(a.t) and is_vtuple(b.t) and a.t != b.t:
            # (items of a type and of that type or None: of the latter)
            ia = targs(a.t)[0]
            ib = targs(b.t)[0]
            t = a.t if is_opt(ia) and unopt(ia) == ib else b.t if is_opt(ib) and unopt(ib) == ia else ""
            if t == "":
                self.err(f"unsupported operand types for +: {typestr(a.t)} and {typestr(b.t)} (a runtime-length tuple holds items of one type)")
        elif not is_vtuple(a.t) or not is_vtuple(b.t):
            # (so too a fixed tuple's items that are None, or of the type or None)
            o = self.optional(targs(t)[0])
            fixed = targs(a.t) if is_tuple(a.t) else targs(b.t)
            if o != "" and o != targs(t)[0] and len([x for x in fixed if x == "None" or x == o]) > 0:
                t = self.ctype("vtuple", [o])
        return Val(self.rt("pys_vtuple_concat", "ptr", [f"ptr {self.coerce(a, t).v}", f"ptr {self.coerce(b, t).v}"]), t)
    if op == "*" and is_tuple(a.t) and b.t == "int":
        if b.v.startswith("%"):
            self.err(f"{typestr(a.t)} * n needs a constant n (its length is part of its type)")
        ts = targs(a.t)
        count = max(0, int(b.v))
        # For a nonempty tuple, size = 6 + count * (len(a.t) - 6); divide first so
        # even sys.maxsize cannot overflow in the self-hosted compiler. () stays ().
        if len(ts) > 0 and count > (TYPE_SIZE - 6) // (len(a.t) - 6):
            self.err(f"type representation exceeds {TYPE_SIZE} bytes; simplify the type or annotate template parameters")
        return self.tuple_([self.tget(a, i % len(ts)) for i in range(len(ts) * count)])
    if op == "*" and a.t == "int" and (b.t == "str" or b.t == "bytes" or is_list(b.t) or is_tuple(b.t)):
        return self.arith(op, b, a)
    if op == "+" and is_list(a.t) and is_list(b.t):
        if self.dyn_policy(self.line) and all(self.dyn_boxable(elem(v.t)) == "" and not contains_typed_vtuple(elem(v.t)) for v in [a, b]):
            # Concatenation owns a fresh result, so its slots may hold boxes even
            # though either source keeps its typed storage. Read each original
            # item through the normal identity-aware path; do not convert an
            # aliased source list or copy a mutable item into a different layout.
            return boxed_list_items(self, [a, b])
        self.err(f"unsupported operand types for +: {typestr(a.t)} and {typestr(b.t)} (a list holds items of one type)")
    if op == "|" and is_dict(a.t) and is_dict(b.t):
        # a | b: a copy of a, updated with b (dict_or: PyDict_Copy, then dict_update_arg)
        if b.t != a.t:
            self.err(f"unsupported operand types for {shown if shown != '' else op}: {typestr(a.t)} and {typestr(b.t)} (a dict holds keys and values of one type each)")
        r = self.rt("pys_dict_copy", "ptr", [f"ptr {a.v}"], self.key_fx(targs(a.t)[0]))
        self.rt("pys_dict_update", "void", [f"ptr {r}", f"ptr {b.v}"], self.key_fx(targs(a.t)[0]))
        return Val(r, a.t)
    if op == "%" and a.t == "str":
        # CPython formats with any str on the left; only a literal format is compiled (percent)
        self.err(runtime_format("%"))
    # A recursive inferred call temporarily keeps a void ABI. If this operation
    # rejects its value, report the missing return type, not a spurious NoneType.
    # Successful operations (including user methods accepting None) keep working.
    for v in [a, b]:
        if v.infer_from != "":
            self.err(f"cannot infer what {v.infer_from}() returns: its recursive return type is unresolved; annotate its return type")
    # CPython's TypeError, at compile time
    an = tname(a.t)
    bn = tname(b.t)
    if op == "+" and (a.t == "str" or is_list(a.t) or is_tuple(a.t)):
        self.err(f'can only concatenate {an} (not "{bn}") to {an}')
    if op == "+" and a.t == "bytes":
        self.err(f"can't concat {bn} to bytes")
    sq = a.t == "str" or a.t == "bytes" or is_list(a.t) or is_tuple(a.t)
    if op == "*" and (sq or b.t == "str" or b.t == "bytes" or is_list(b.t) or is_tuple(b.t)):
        self.err(f"can't multiply sequence by non-int of type '{bn if sq else an}'")
    self.err(f"unsupported operand type(s) for {shown if shown != '' else '** or pow()' if op == '**' else op}: '{an}' and '{bn}'")
    return a

def gen_complex_value(self, re: Val, im: Val) -> Val:
    # a new complex number of floats re and im: an object of lib/_pystachy_complex.py's class
    o = self.new_obj(COMPLEXC)
    self.call_fn(self.classes[COMPLEXC].methods["__init__"], [o], [self.vnode(re), self.vnode(im)], direct=True)
    return o

def gen_complex_parts(self, v: Val) -> list[Val]:
    # an operand of complex arithmetic as its two floats: a complex number's parts, and an int's or
    # a float's float(x) and 0.0, as CPython's TO_COMPLEX converts it (a promoting int too large
    # for a float raises OverflowError)
    if v.t == COMPLEXC:
        ci = self.classes[COMPLEXC]
        return [Val(self.mload('float', self.fgep(v, ci.fpos[f])), "float") for f in ["real", "imag"]]
    return [self.as_float(v), Val(fbits("0.0"), "float")]

def gen_complex_arith(self, op: str, a: Val, b: Val, shown: str) -> Val:
    # a op b of a complex number and a number, in either order: both as their floats, in the order
    # written (complex_parts), then lib/_pystachy_complex.py's function of op; CPython's TypeError
    # at compile time for an operator complex numbers do not have (//, %, <<, ...)
    fn = "_sum" if op == "+" else "_diff" if op == "-" else "_prod" if op == "*" else "_quot" if op == "/" else "_pow" if op == "**" else ""
    if fn == "":
        self.err(f"unsupported operand type(s) for {shown if shown != '' else op}: '{tname(a.t)}' and '{tname(b.t)}'")
    # (a complex number's object may be None, a complex | None's: CPython's TypeError names it)
    sym = shown if shown != "" else "** or pow()" if op == "**" else op
    an = a.t == COMPLEXC and a.v not in self.nn
    bn = b.t == COMPLEXC and b.v not in self.nn
    anull = self.ptr_cmp('==', a, Val('null', 'None')).v if an else ""
    bnull = self.ptr_cmp('==', b, Val('null', 'None')).v if bn else ""
    if an and bn:
        self.guard(self.scalar('and', [Val(anull, 'bool'), Val(bnull, 'bool')]), f"TypeError: unsupported operand type(s) for {sym}: 'NoneType' and 'NoneType'")
    if an:
        self.guard(anull, f"TypeError: unsupported operand type(s) for {sym}: 'NoneType' and '{tname(b.t)}'")
    if bn:
        self.guard(bnull, f"TypeError: unsupported operand type(s) for {sym}: '{tname(a.t)}' and 'NoneType'")
    ps = self.complex_parts(a) + self.complex_parts(b)
    r = self.call_fn(self.funcs[COMPLEXS + "$" + fn], [], [self.vnode(x) for x in ps])
    self.nn[r.v] = True  # (each function makes a new object)
    return r

def gen_complex_cmp(self, op: str, a: Val, b: Val, checked: bool = False) -> Val:
    # a == b or a != b of a complex number and a number, as complex_richcompare: equal parts; a
    # float equal to the real part, with an imaginary part of 0.0; an int equal to the real part
    # exactly (a float's comparison with an int), with an imaginary part of 0.0. Ordering is
    # CPython's TypeError, at compile time. checked: a complex operand is known not to be None
    if op != "==" and op != "!=":
        self.err(f"'{op}' not supported between instances of '{tname(a.t)}' and '{tname(b.t)}'")
    nulls = [self.ptr_cmp('==', x, Val('null', 'None')).v for x in [a, b] if x.t == COMPLEXC and x.v not in self.nn] if not checked else []
    if len(nulls) > 0:
        # (a complex number's object may be None, a complex | None's, which equals only None)
        anynull = nulls[0] if len(nulls) == 1 else self.scalar('or', [Val(nulls[0], 'bool'), Val(nulls[1], 'bool')])
        none = self.label()
        some = self.label()
        end = self.label()
        ph = Ins("phi", "bool", "")
        self.cbr(anynull, none, some)
        self.place(none)
        eqn = self.scalar('and', [Val(nulls[0], 'bool'), Val(nulls[1], 'bool')]) if len(nulls) == 2 else "false"
        self.incoming(ph, eqn if op == "==" else self.scalar('xor', [Val(eqn, 'bool'), Val('true', 'bool')]), self.cur)
        self.br(end)
        self.place(some)
        r = self.complex_cmp(op, a, b, True)
        self.incoming(ph, r.v, self.cur)
        self.br(end)
        self.place(end)
        return Val(self.phi(ph), "bool")
    c = a if a.t == COMPLEXC else b
    o = b if a.t == COMPLEXC else a
    cp = self.complex_parts(c)
    zero = Val(fbits("0.0"), "float")
    eq = ""
    if o.t == COMPLEXC:
        op2 = self.complex_parts(o)
        eq = self.scalar('and', [Val(self.num_cmp('==', cp[0], op2[0]).v, 'bool'), Val(self.num_cmp('==', cp[1], op2[1]).v, 'bool')])
    elif o.t == "float":
        eq = self.scalar('and', [Val(self.num_cmp('==', cp[0], o).v, 'bool'), Val(self.num_cmp('==', cp[1], zero).v, 'bool')])
    else:
        eq = self.scalar('and', [Val(self.num_cmp('==', cp[1], zero).v, 'bool'), Val(self.cmp2("==", cp[0], self.as_int(o) if o.t == "bool" else o).v, 'bool')])
    return Val(eq, "bool") if op == "==" else Val(self.scalar('xor', [Val(eq, 'bool'), Val('true', 'bool')]), "bool")

def gen_complex_ueq(self, op: str, a: Val, b: Val) -> Val:
    # a == b or a != b where a union is one side and a complex number, or a union holding one, is
    # either side; runtime.c's union descriptors compare no complex member (1 == 1+0j across
    # members). The union's members are chosen by the tag, None first: each value compared with
    # the other side by cmp2 (complex_cmp, or this again for another union), but where their kinds
    # differ (a str, a number, None), which no value of the other kind equals in CPython
    v = a if is_union(unopt(a.t)) else b
    o = b if v is a else a
    # (a class's union, complex | C, is a null box where it is None, as a union | None's is)
    members = (["None"] if is_opt(v.t) or (self.reference_union(v.t) and v.v not in self.nn) else []) + umembers(unopt(v.t))
    end = self.label()
    ph = Ins("phi", "bool", "")
    for i in range(len(members)):
        m = members[i]
        hit = self.label()
        miss = self.label() if i + 1 < len(members) else ""
        if miss == "":
            self.br(hit)
        elif m == "None":
            self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, hit, miss)
        else:
            self.cbr(self.utest(v, [m], False), hit, miss)
        self.place(hit)
        r = ""
        km = eq_kind(m)
        ko = eq_kind(o.t)
        if not is_union(unopt(o.t)) and not is_opt(o.t) and km != "" and ko != "" and km != ko and not (m == "None" and o.t in self.classes):
            # (but an object, a complex number's, may be None, which None equals: cmp2's identity
            # test; an object of another class answers by its own __eq__, also reflected; and two
            # containers of one kind, a list[int] and a list[float], compare their items)
            r = "false" if op == "==" else "true"
        else:
            x = Val("null", "None") if m == "None" else self.uget(Val(v.v, unopt(v.t)), m)
            r = (self.cmp2(op, x, o) if v is a else self.cmp2(op, o, x)).v
        self.incoming(ph, r, self.cur)
        self.br(end)
        if miss != "":
            self.place(miss)
    self.place(end)
    return Val(self.phi(ph), "bool")


def eq_kind(t: str) -> str:
    # what kind of value equality compares a value of type t with, where a value of another kind is
    # never equal to it in CPython: numbers (exactly, across int, float, bool and complex), strs,
    # bytes, None, lists, dicts, tuples or sets; "" for an object's, whose __eq__ may take anything
    if t in ["int", "float", "bool", BIG, COMPLEXC]:
        return "num"
    if t == "str" or t == "bytes" or t == "None":
        return t
    if is_list(t) or is_dict(t) or is_set(t):
        return t[: t.find("[")].replace("frozenset", "set")
    if is_tuple(t) or is_vtuple(t):
        return "tuple"
    return ""

def known_list(self, n: Node) -> bool:
    # keys() and items() stored in a variable have list storage too. Only skip the
    # hashability check for a display, or a name bound once to a display. In
    # particular a parameter, a captured variable or a comprehension's target
    # can hold a view even if a later assignment gives that name a list.
    if n.kind in ["list", "listcomp"]:
        return True
    if n.kind != "name" or n.s in self.compvars:
        return False
    name = n.s
    if self.globread(name):
        # module_anns and module_values count every binding, including writes
        # from other modules. Require the display in the defining module itself:
        # a from-import may also appear in globvalues.
        if (name not in self.globvalues and name not in self.globanns) or name in self.globalts or owner(name) not in self.inits:
            return False
        scope = self.inits[owner(name)].node
    else:
        f = self.curfn
        if f.node.kind != "def" or name in f.params or name in self.nlw or name in self.cells or name not in self.assigned:
            return False
        scope = f.node.kids[2]
        writes: dict[str, int] = {}
        constant_writes(scope, writes)
        if writes.get(name, 0) != 1:
            return False
    for st in scope.kids:
        if ((st.kind == "assign" and len(st.kids) == 2) or (st.kind == "annassign" and len(st.kids) == 3)) and st.kids[0].kind == "name" and st.kids[0].s == name:
            return st.kids[-1].kind in ["list", "listcomp"]
    return False


def object_in(self, op: str, a: Val, b: Val, rhs: Node | None) -> Val:
    if rhs is None or not known_list(self, rhs):
        self.search_check(b, a)
    found = self.list_scan(b, a, [Val("0", "int"), Val("9223372036854775807", "int")], "in")
    return found if op == "in" else Val(self.scalar('xor', [found, Val('true', 'bool')]), "bool")


def gen_compare(self, n: Node) -> Val:
    tc = self.refl_type_cmp(n)  # (type(a) is C, type(a) == type(b): reflection.py)
    if tc is not None:
        return tc
    if n.s == "==" or n.s == "!=":
        indexed = n.kids[0]
        literal = n.kids[1]
        if literal.kind == "index":
            indexed = n.kids[1]
            literal = n.kids[0]
        # An ASCII character has exactly one encoding even in a string with raw
        # invalid bytes. A literal with an import guard must still run in order.
        if indexed.kind == "index" and literal.kind == "str" and literal.mchk == "" and len(literal.s) == 1 and ord(literal.s) < 128:
            point_at = self.indexed_ord(indexed)
            if point_at is not None:
                return self.num_cmp(n.s, point_at, Val(str(ord(literal.s)), "int"))
    ops = n.s.split(",")
    if len(ops) == 1 and ops[0] in ICMP and self.dict_view(n.kids[0]) != "" and self.dict_view(n.kids[0]) == self.dict_view(n.kids[1]):
        # d.keys() == e.keys(), d.items() <= e.items(): set comparisons (dict_view_cmp) where
        # the dicts' types allow them. A dict's view has no effect of its own, and reads the
        # dict as it is when compared: both dicts run first
        view = self.dict_view(n.kids[0])
        left = self.expr(n.kids[0].kids[0].kids[0], "")
        right = self.expr(n.kids[1].kids[0].kids[0], "")
        if is_dict(left.t) and is_dict(right.t) and targs(left.t)[0] == targs(right.t)[0] and (view == "keys" or left.t == right.t):
            return self.dict_view_cmp(ops[0], view == "items", left, right)
        return self.cmp2(ops[0], self.method(left, view, []), self.method(right, view, [], resultsoft=True))
    if len(ops) == 1 and (n.kids[0].kind == "list" or n.kids[0].kind == "dict") and (len(n.kids[0].kids) == 0 or nones(n.kids[0])):
        # [] == xs, {} in ds, [None] == xs: an empty display, or one of None, takes its type
        # from the other side (it has nothing to evaluate first)
        b = self.expr(n.kids[1], "")
        if ops[0] == "in" or ops[0] == "not in" or ops[0] in BCMP:
            # (an object of a class deriving from a builtin container, compared or searched as
            # that container where its class leaves it the method: builtin_bases.py)
            b = self.bdecay(b, BIN if ops[0] == "in" or ops[0] == "not in" else [BCMP[ops[0]][1]])
        w = b.t
        if ops[0] == "in" or ops[0] == "not in":
            w = elem(b.t) if is_list(b.t) else targs(b.t)[0] if is_dict(b.t) else ""
        if (ops[0] == "in" or ops[0] == "not in") and b.t in self.classes and b.t not in self.nts:
            # x in o: the type of __contains__'s parameter, or of the items __iter__ steps through
            ms = self.classes[b.t].methods
            if "__contains__" in ms:
                w = self.argtype(b.t, "__contains__", 1, "")
            elif "__iter__" in ms and is_list(ms["__iter__"].ret):
                w = elem(ms["__iter__"].ret)
        if len(n.kids[0].kids) > 0:
            self.soft = n.kids[0]
        return self.cmp2(ops[0], self.expr(n.kids[0], w, resultsoft=True), b)
    # (x is None reads a local that only None was assigned to so far, see none_type)
    self.nonecmp = len(ops) == 1 and n.kids[1].kind == "None" and n.kids[0].kind == "name" and (ops[0] == "is" or ops[0] == "is not" or ops[0] == "==" or ops[0] == "!=")
    self.cmpnode = n.kids[0] if len(ops) == 1 and n.kids[1].kind == "None" and (ops[0] == "is" or ops[0] == "is not") else self.nokey
    if len(ops) == 1 and (ops[0] == "in" or ops[0] == "not in") and self.lookup_key(n.kids[0]):
        t = unopt(self.probe_type(n.kids[1]))
        if is_dict(t) or is_set(t):
            self.stkkey = n.kids[0]  # ((i, j) in memo)
    a = self.expr(n.kids[0], set_beside_any(self, n.kids[0], n.kids[1]))
    self.stkkey = self.nokey
    self.nonecmp = False
    self.cmpnode = self.nokey
    if len(ops) == 1 and (ops[0] == "in" or ops[0] == "not in") and n.kids[1].kind == "attr" and self.dotted(n.kids[1]) == "os.environ":
        # name in os.environ: whether the variable is set
        name = self.coerce(a, "str", "the name tested in os.environ")
        value = Val(self.rt("pys_getenv", "ptr", [f"ptr {name.v}", "ptr null"], "", "opt[str]"), "opt[str]")
        return self.ptr_cmp("!=" if ops[0] == "in" else "==", value, Val("null", "None"))
    if len(ops) == 1 and (ops[0] == "in" or ops[0] == "not in") and self.iterator_call(n.kids[1]) and n.kids[1].kids[0].s == "range":
        # x in range(...): arithmetic, as CPython's range.__contains__ does for ints; an int |
        # None that is None equals no item
        nn = ""
        if a.t == BIGOPT:
            nn = self.ptr_cmp('!=', a, Val('null', 'None')).v
            a = self.big_opt_or(a, "0")  # (an int | None of a module that opts in: bigints.py)
        elif is_sopt(a.t) and unopt(a.t) != "float":
            nn = self.ptr_cmp('!=', a, Val('null', 'None')).v
            a = Val(self.optint(a, "0"), "int")
        if a.t == BIG:
            # (a promoting int past 64 bits is in no range: its bounds are 64-bit)
            fits = self.big_fits([a])
            nn = fits if nn == "" else self.scalar('and', [Val(nn, "bool"), Val(fits, "bool")])
            # The bounds and a zero step must still be checked even on a
            # miss. Pass a valid query to range.has on either path and
            # discard its result below when the original value did not fit.
            a = Val(self.select(fits, self.big_lo(a), Val("0", "int")), "int")
        if a.t != "int" and a.t != "bool":
            self.err(f"'in range(...)' needs an int, not {typestr(a.t)}")
        vs = self.range_args(n.kids[1].kids[1:])
        hit = self.rt("pys_range_has", "i64", [f"i64 {self.as_int(a).v}", f"i64 {vs[0]}", f"i64 {vs[1]}", f"i64 {vs[2]}"])
        if nn != "":
            hit = self.select(nn, Val(hit, "int"), Val("0", "int"))
        return self.num_cmp('!=' if ops[0] == 'in' else '==', Val(hit, "int"), Val('0', "int"))
    if len(ops) == 1 and (ops[0] == "in" or ops[0] == "not in") and self.dict_view(n.kids[1]) != "":
        # x in d.keys(), (k, v) in d.items(): a lookup in d, as CPython's views make it
        return self.dict_view_has(ops[0], self.dict_view(n.kids[1]), a, n.kids[1].kids[0].kids[0])
    if len(ops) == 1:
        w = a.t
        if (ops[0] == "==" or ops[0] == "!=") and self.bdecays(a.t, [BCMP[ops[0]][0]]):
            w = unopt(self.bview(a).t)  # (o == []: the display is the builtin container's: builtin_bases.py)
        rhs = n.kids[1]
        if (ops[0] == "in" or ops[0] == "not in") and unopt(a.t) == "str" and rhs.kind == "list" and 0 < len(rhs.kids) <= 8 and all(e.kind == "str" or e.kind == "None" for e in rhs.kids):
            # A short list of string/None literals cannot escape or run user code.
            # Compare its items directly, in order, without allocating the list.
            # The needle was evaluated once above; retain tuple membership's
            # item-first equality and stop at the first match.
            end = self.label()
            ph = Ins("phi", "bool", "")
            for e in rhs.kids:
                self.titem_eq(self.expr(e, ""), a, end, ph, "true")
            self.incoming(ph, "false", self.cur)
            self.br(end)
            self.place(end)
            found = self.phi(ph)
            return Val(found if ops[0] == "in" else self.scalar('xor', [Val(found, 'bool'), Val('true', 'bool')]), "bool")
        if (ops[0] == "in" or ops[0] == "not in") and n.kids[1].kind == "list" and (is_list(a.t) or is_dict(a.t)):
            w = self.ctype("list", [a.t])  # (xs in [[1], [2]]: a list of such)
        if (ops[0] == "in" or ops[0] == "not in") and n.kids[1].kind == "set" and folds(mk("tuple", "", n.line, n.kids[1].kids)):
            # x in {1, 2, 3}: CPython's AST optimizer makes a display of constants there a
            # frozenset constant (see set_display)
            return self.cmp2(ops[0], a, self.set_display(n.kids[1], "", True))
        self.soft = n.kids[1]  # (a display there may hold what may be None where a holds none)
        b = self.expr(n.kids[1], w, resultsoft=True)
        if a.t == "dyn" and ops[0] in ["in", "not in"] and not self.curfn.cmpops and self.list_object_searchable(b.t):
            return object_in(self, ops[0], a, b, rhs)
        return self.cmp2(ops[0], a, b)
    l3 = self.label()
    ph = Ins("phi", "bool", "")
    r = a
    for i in range(len(ops)):
        self.branch += 1 if i > 0 else 0
        b = self.expr(n.kids[i + 1], a.t, resultsoft=True)
        self.branch -= 1 if i > 0 else 0
        if a.t == "dyn" and ops[i] in ["in", "not in"] and not self.curfn.cmpops and self.list_object_searchable(b.t):
            r = object_in(self, ops[i], a, b, n.kids[i + 1])
        else:
            r = self.cmp2(ops[i], a, b)
        if i < len(ops) - 1:
            nx = self.label()
            if self.term:
                # (a link that always raises, as one of inherit_cmp's may: the rest of the chain
                # is dead code, and its edge to the join leaves the block of its own that follows)
                self.place(self.label())
            self.incoming(ph, "false", self.cur)
            self.cbr(r.v, nx, l3)
            self.place(nx)
        a = b
    if not self.term:
        self.incoming(ph, r.v, self.cur)  # (a last link that always raises has no edge to the join)
    self.br(l3)
    self.place(l3)
    self.narrowed = self.forget_walrus(self.narrowed, n.kids[2:])  # (operands that may not run)
    return Val(self.phi(ph), "bool")

def gen_exc_id(self, v: Val) -> Val:
    # what an exception is, for is and ==: the object of an exception class it raises, if it
    # raises one (each raise of it makes an exception of its own), else itself
    if v.t == "opt[exc]":
        # A nullable caught exception still holds an Exc wrapper, unlike a user
        # exception object's pointer. Do not read that wrapper when it is None.
        e0 = self.cur
        lsome = self.label()
        ldone = self.label()
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, ldone, lsome)
        self.place(lsome)
        identity = self.rt("pys_exc_id", "ptr", [f"ptr {v.v}"])
        e1 = self.cur
        self.br(ldone)
        self.place(ldone)
        ph = Ins("phi", "opt[exc]", "")
        self.incoming(ph, "null", e0)
        self.incoming(ph, identity, e1)
        return Val(self.phi(ph), "opt[exc]")
    return Val(self.rt("pys_exc_id", "ptr", [f"ptr {v.v}"]), "exc") if v.t == "exc" else v

def gen_exc_eq(self, t: str, what: str = "") -> None:
    # == compares exceptions (of type t, or inside t) by identity: not where an exception
    # class defines __eq__ or __ne__, which CPython calls for one that an exception may be
    if not self.ueq_type(t) and "E" in self.desc(t, "repr"):
        for c in self.classes.values():
            if c.exc != "" and ("__eq__" in c.methods or "__ne__" in c.methods):
                m = "__eq__" if "__eq__" in c.methods else "__ne__"
                what = what if what != "" else "between exceptions" if t == "exc" else f"between values of type {typestr(t)}"
                self.err(f"== {what} is not supported where an exception class defines {m} ({short(c.name)} does): compare objects of the class itself, or use 'is'")

def gen_titem_eq(self, item: Val, a: Val, hit: str, ph: Ins | None, value: str, lenient: bool = False) -> bool:
    # whether tuple item is x, or item == x, as CPython's PyObject_RichCompareBool(item, x, Py_EQ)
    # tests it for in, index() and count(): a branch to hit (where phi ph, if any, takes value)
    # where it is, and on in a new block where it is not; False if no branch can reach hit.
    # lenient (a member of a union of classes, titem_union): objects compare as inherit_cmp's
    # lenient comparison compares them, which no method that cannot take the other makes an error
    if item.t != "dyn" and a.t != "dyn" and (self.reference_union(item.t) or self.reference_union(a.t)):
        return self.titem_union(item, a, hit, ph, value)
    if item.t != "dyn" and a.t != "dyn" and not is_union(unopt(item.t)) and not is_union(unopt(a.t)):
        # a class object and a builtin class named beside one, as in type(x) in (int, float),
        # whose items are the builtin functions' values: its class object, and then identity,
        # as == compares them (class_values.py), unless an object's class asks with __eq__
        if is_clsval(unopt(a.t)) and self.refl_builtin_class(item.t) != "":
            item = self.class_value_builtin(item)
        elif is_clsval(unopt(item.t)) and self.refl_builtin_class(a.t) != "":
            a = self.class_value_builtin(a)
        if (is_clsval(unopt(item.t)) or is_clsval(unopt(a.t))) and not self.class_value_asks("==", item, a):
            c = self.class_value_cmp("==", item, a)
            if c.v == "false":
                return False
            nx = self.label()
            if ph is not None:
                self.incoming(ph, value, self.cur)
            self.cbr(c.v, hit, nx)
            self.place(nx)
            return True
    u = unopt(item.t)
    if lenient and (item.t == "file" or a.t == "file"):
        # (a file compares by identity, as CPython's do; where the other is an object of a class,
        # its __eq__ then runs, as CPython calls it once the file's declines)
        if not self.isref(item.t) or not self.isref(a.t):
            return False
        nf = self.label()
        if ph is not None:
            self.incoming(ph, value, self.cur)
        self.cbr(self.ptr_cmp('==', item, a).v, hit, nf)
        self.place(nf)
        if item.t in self.classes or a.t in self.classes:
            c = self.inherit_cmp("==", item, a, True)
            nx = self.label()
            if ph is not None:
                self.incoming(ph, value, self.cur)
            self.cbr(c.v, hit, nx)
            self.place(nx)
        return True
    identity = (item.t in self.classes or is_list(u) or is_dict(u) or is_set(u) or is_tuple(u) or is_vtuple(u)) and self.isref(a.t)
    if (item.t == "dyn" or a.t == "dyn") and self.comparable(item.t, a.t):
        # (an Any value: the same value first, also a float's, as the runtime's dyn_eqitem tests
        # the items of a list of Any values; then ==, which may run a class's __eq__. The test
        # comes before the phi's entry, which names the block that branches: boxing the other
        # operand for it may branch, as a promoting int's and a value's that may be None do, #2259)
        nx = self.label()
        same = self.dyn_search_same(item, a).v
        if ph is not None:
            self.incoming(ph, value, self.cur)
        self.cbr(same, hit, nx)
        self.place(nx)
        identity = True
    elif self.idhere() and numeric_identity(item.t) and numeric_identity(a.t) and (item.idfrom != "" or item.idslot != ""):
        # Numeric runtime tuple items carry their original box, including NaNs.
        # Equality alone cannot implement Python's identity-first item search.
        nx = self.label()
        same = self.ptr_cmp("==", self.dyn_id_box(item), self.dyn_id_box(a)).v
        if ph is not None:
            self.incoming(ph, value, self.cur)
        self.cbr(same, hit, nx)
        self.place(nx)
        identity = True
    elif is_union(u) or is_union(unopt(a.t)):
        identity = self.union_same(item, a, hit, ph, value)
    elif identity:
        # (an object, list, dict, set or tuple, also one that may be None, is found
        # by identity first, as the runtime's eqitem finds a list's item: xs in (xs,)
        # with xs = [nan]; a number has no identity here, see the deviation about NaN,
        # and a str's is its value)
        nx = self.label()
        if ph is not None:
            self.incoming(ph, value, self.cur)
        self.cbr(self.ptr_cmp('==', item, a).v, hit, nx)
        self.place(nx)
    # Named tuples and homogeneous runtime tuples compare as tuples, including
    # numeric and optional element layouts accepted by ordinary equality.
    wide = [x for x in [item, a] if self.nt_wide(x) and "__eq__" not in self.classes[x.t].methods]
    if len(wide) > 0:
        return self.titem_nt(item, a, wide[0] is item, hit, ph, value, lenient) or identity
    if item.t in self.nts and "__eq__" not in self.classes[item.t].methods:
        item = self.ntup(item)
    if a.t in self.nts and "__eq__" not in self.classes[a.t].methods:
        a = self.ntup(a)
    if (item.t == BIG) != (a.t == BIG) and self.big_union(a if item.t == BIG else item):
        return self.titem_big(item, a, item.t == BIG, hit, ph, value, lenient) or identity
    if len(self.bsubn) > 0:
        # (an object of a class deriving from a builtin container beside one whose __eq__ takes
        # only the container: that, as == hands it over, builtin_bases.py)
        ab = self.bsearched(item, a)
        item = ab[0]
        a = ab[1]
    paired = item.t != a.t and self.ueq_type(item.t) and self.ueq_type(a.t) and not (self.isnum(item.t) and self.isnum(a.t))
    setpair = is_set(item.t) and is_set(a.t) and self.wider(selem(item.t), selem(a.t)) != ""
    nested = self.dyn_pairs() and self.container_pair_type(item.t, a.t)
    if not paired and not nested and not setpair and not self.comparable(item.t, a.t) and self.boxwider(item.t, a.t) == "":
        # item == x of types whose values are never equal: CPython still calls the
        # item's __eq__(x), or where the item's class has none (a builtin type's
        # declines) x's __eq__(item); with neither, they are not equal. An object of a class
        # with subclasses calls its runtime class's (#1430), as == does (inherit_cmp)
        runtime = [x for x in [item.t, a.t] if x in self.classes and self.classes[x].exc == "" and self.classes[x].tag != 0 and len(self.cmp_kinds(x)) > 1]
        if self.enum_scalar(unopt(item.t), unopt(a.t)):
            c = self.enum_compare("==", item, a, True)
        elif len(runtime) > 0 or (lenient and (item.t in self.classes or a.t in self.classes)) or self.cmp_declining("==", item.t, a.t):
            c = self.inherit_cmp("==", item, a, True)
        else:
            c = self.foreign_eq(item, a)
        if c.t != "":
            nx = self.label()
            if ph is not None:
                self.incoming(ph, value, self.cur)
            self.cbr(c.v, hit, nx)
            self.place(nx)
        return identity or c.t != ""
    if paired:
        r = self.rt("pys_eq_pair", "i64", ["i64 " + self.to_slot(item), "i64 " + self.to_slot(a), f"ptr {self.sconst(self.desc(item.t, '=='))}", f"ptr {self.sconst(self.desc(a.t, '=='))}"])
        c = self.num_cmp('!=', Val(r, "int"), Val('0', "int"))
    elif lenient and (item.t in self.classes or a.t in self.classes):
        c = self.inherit_cmp("==", item, a, True)
    else:
        c = self.cmp2("==", item, a)
    nx = self.label()
    if ph is not None:
        self.incoming(ph, value, self.cur)
    self.cbr(c.v, hit, nx)
    self.place(nx)
    return True

def gen_titem_union(self, item: Val, a: Val, hit: str, ph: Ins | None, value: str) -> bool:
    # titem_eq where tuple item or x is a union of classes' objects or files (#1432): None where
    # it is a null box, else its member's object, chosen by the tag, compared as an object of that
    # class is, the same object first (titem_eq, lenient); the other side may be such a union too
    v = item if self.reference_union(item.t) else a
    o = a if v is item else item
    done = self.label()
    found = False
    if v.v not in self.nn:
        # (a class's union holds None as a null box, as a class's object is null)
        some = self.label()
        none = self.label()
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, none, some)
        self.place(none)
        nv = Val("null", "None")
        if self.titem_eq(nv if v is item else o, o if v is item else nv, hit, ph, value, True):
            found = True
        self.br(done)
        self.place(some)
    ms = umembers(unopt(v.t))
    for i in range(len(ms)):
        arm = self.label()
        nx = self.label() if i + 1 < len(ms) else done
        if i + 1 < len(ms):
            self.cbr(self.utest(v, [ms[i]], False), arm, nx)
        else:
            self.br(arm)
        self.place(arm)
        x = self.uget(Val(v.v, unopt(v.t)), ms[i])
        self.nn[x.v] = True
        if self.titem_eq(x if v is item else o, o if v is item else x, hit, ph, value, True):
            found = True
        self.br(done)
        if i + 1 < len(ms):
            self.place(nx)
    self.place(done)
    return found

def gen_titem_nt(self, item: Val, a: Val, left: bool, hit: str, ph: Ins | None, value: str, lenient: bool = False) -> bool:
    # titem_eq of tuple item and x, where item (left) or x is a NamedTuple whose fields ntup would
    # narrow (nt_wide): None where it is None, else the tuple of its fields as they are, as
    # nt_eq compares them; the other may be such a NamedTuple too. Keep a union member's
    # lenient comparison when either side is split into None and its fields.
    v = item if left else a
    none = self.label()
    some = self.label()
    done = self.label()
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, none, some)
    self.place(none)
    nv = Val("null", "None")
    found = self.titem_eq(nv if left else item, a if left else nv, hit, ph, value, lenient)
    self.br(done)
    self.place(some)
    t = self.ntup(v, True)
    if self.titem_eq(t if left else item, a if left else t, hit, ph, value, lenient):
        found = True
    self.br(done)
    self.place(done)
    return found

def gen_big_union(self, v: Val) -> bool:
    # whether titem_big compares a promoting int with v: a closed union of builtin scalars or
    # containers (also one that may be None, or a recursive alias's), which holds a 64-bit int
    # (bigints.py); a union of classes (titem_union) or with complex numbers compares otherwise
    t = unopt(self.rec_type(v.t))
    return is_union(t) and not self.reference_union(t) and COMPLEXC not in umembers(t) and self.ueq_type(t)

def gen_titem_big(self, item: Val, a: Val, left: bool, hit: str, ph: Ins | None, value: str, lenient: bool = False) -> bool:
    # titem_eq of tuple item and x, where item (left) or x is a promoting int and the other a
    # union that big_union takes (#1354). Where the promoting int fits 64 bits, its 64-bit int
    # compares with the union as an int does; its low word is read on that branch only. Past
    # 64 bits it equals no int or bool the union may hold, only a float of its value, which
    # pys_big_cmp_float compares exactly, as CPython compares an int with a float.
    w = item if left else a
    o = a if left else item
    fit = self.label()
    wide = self.label()
    done = self.label()
    self.cbr(self.big_fits([w]), fit, wide)
    self.place(fit)
    lo = Val(self.big_lo(w).v, "int")
    found = self.titem_eq(lo if left else item, a if left else lo, hit, ph, value, lenient)
    self.br(done)
    self.place(wide)
    u = Val(o.v, self.rec_type(o.t))
    if "float" in umembers(unopt(u.t)):
        isfloat = self.label()
        self.cbr(self.utest(u, ["float"], is_opt(u.t) and o.v not in self.nn), isfloat, done)
        self.place(isfloat)
        c = self.big_float_cmp("==", w, self.uget(Val(u.v, unopt(u.t)), "float"))
        if ph is not None:
            self.incoming(ph, value, self.cur)
        self.cbr(c.v, hit, done)
        found = True
    else:
        self.br(done)
    self.place(done)
    return found

def gen_union_same(self, item: Val, a: Val, hit: str, ph: Ins | None, value: str) -> bool:
    # Tuple search finds the same underlying object, even in separately boxed unions,
    # including a complex number with a NaN component. Test None before loading a union's
    # tag, then compare only compatible members. This identity fast path does not
    # instantiate any member's equality method; titem_eq dispatches equality afterwards.
    sides: list[list[str]] = []
    for x in [item, a]:
        ms = umembers(unopt(x.t)) if is_union(unopt(x.t)) else [unopt(x.t)]
        sides.append([m for m in ms if m in self.classes or m == "file" or is_list(m) or is_dict(m) or is_set(m) or is_tuple(m) or is_vtuple(m)])
    pairs: list[list[str]] = []
    for m1 in sides[0]:
        for m2 in sides[1]:
            if m1 == m2 or (m1 in self.classes and m2 in self.classes and (self.derives(m1, m2) or self.derives(m2, m1))):
                pairs.append([m1, m2])
    if len(pairs) == 0 and not self.reference_union(item.t) and not self.reference_union(a.t):
        return False
    nulls = [self.isnull(item), self.isnull(a)]
    if nulls[0] != "false" and nulls[1] != "false":
        nx = self.label()
        if ph is not None:
            self.incoming(ph, value, self.cur)
        self.cbr(self.scalar('and', [Val(nulls[0], 'bool'), Val(nulls[1], 'bool')]), hit, nx)
        self.place(nx)
    for pair in pairs:
        test = "true"
        for j in range(2):
            x = item if j == 0 else a
            if is_union(unopt(x.t)):
                # (a class's union is a null box where it is None, as a union | None's is, and so
                # is a union of objects and scalars: object_union)
                held = self.utest(x, [pair[j]], (is_opt(x.t) or self.reference_union(x.t) or self.object_union(x.t)) and x.v not in self.nn)
                test = held if test == "true" else self.scalar('and', [Val(test, 'bool'), Val(held, 'bool')])
        same = self.label()
        nx = self.label()
        self.cbr(test, same, nx)
        self.place(same)
        ps = [x if not is_union(unopt(x.t)) else self.uget(Val(x.v, unopt(x.t)), pair[0] if x is item else pair[1]) for x in [item, a]]
        if ph is not None:
            self.incoming(ph, value, self.cur)
        self.cbr(self.ptr_cmp('==', ps[0], ps[1]).v, hit, nx)
        self.place(nx)
    return len(pairs) > 0 or (nulls[0] != "false" and nulls[1] != "false")

def gen_cmp2(self, op: str, a: Val, b: Val, scan: bool = True) -> Val:
    # (scan: whether x in a list, x an Any value, may compare each item with it: gen_cmp3)
    if (op == "in" or op == "not in") and b.t == EMPTYFS:
        return Val("false" if op == "in" else "true", "bool")  # (frozenset() that nothing typed holds nothing)
    if a.t == EMPTYFS or b.t == EMPTYFS:
        ab = self.emptyfs_pair(a, b)
        a = ab[0]
        b = ab[1]
    if self.curfn.cmpops:
        if self.term and (a.v == "undef" or b.v == "undef"):
            return Val("undef", "bool")
        error = comparison_invalid(op, a.t, b.t)
        if error != "" and a.infer_from == "" and b.infer_from == "":
            self.raise_("TypeError", self.sconst(error))
            return Val("undef", "bool")
    if len(self.bsubn) > 0 and op != "is" and op != "is not":
        # (an object of a class deriving from a builtin container compares, and is searched,
        # as that container where the class defines no method for it: builtin_bases.py)
        if op == "in" or op == "not in":
            b = self.bdecay(b, BIN)
        else:
            if self.bkeeps(op, a, b):
                # (the program's method takes such an object as itself, in a program whose
                # every such comparison compiles so)
                return self.bkept(op, a, b)
            ab = self.bcompared(op, a, b)
            a = ab[0]
            b = ab[1]
    return self.cmp3(op, a, b, scan)


def gen_cmp3(self, op: str, a: Val, b: Val, scan: bool = True) -> Val:
    # a op b, cmp2's comparison of the operands it prepared (an object of a class deriving from
    # a builtin container as that container, or as it is: builtin_bases.py)
    if a.t == "dyn" or b.t == "dyn":
        dc = self.dyn_cmp2(op, a, b)  # (a dynamic value's: dynamic.py)
        if dc.t != "":
            return dc
    if (self.is_iface(a.t) or self.is_iface(b.t)) and op != "in" and op != "not in":
        return self.iface_cmp(op, a, b)  # (a value of an interface: its object's identity, interfaces.py)
    if op in ["==", "!=", "<", "<=", ">", ">="] and (self.object_union(a.t) or self.object_union(b.t)):
        # A union that holds objects beside scalars: its member's own comparison, an object's by
        # its methods, selected by the tag before any rule below takes the box for an operand of
        # its own (a class hierarchy's dispatch would compare the box's pointer). So with None
        # for the other operand: an object's __eq__ is asked about None, as a class's is.
        return self.ucmp(op, a, b)
    if op in ICMP and self.enum_scalar(unopt(a.t), unopt(b.t)):
        return self.enum_compare(op, a, b)
    if (a.t == COMPLEXC or b.t == COMPLEXC) and (op == "==" or op == "!=") and all(t == COMPLEXC or t in ["int", "float", "bool", BIG] for t in [a.t, b.t]):
        return self.complex_cmp(op, a, b)
    if (op == "==" or op == "!=") and COMPLEXC in [a.t, b.t] and (is_sopt(a.t) or is_sopt(b.t)):
        return self.optcmp(op, a, b)  # (an int, float or bool | None: None equals only None, a number as complex_cmp compares it)
    if (op == "==" or op == "!=") and (a.t == COMPLEXC) != (b.t == COMPLEXC):
        # a complex number and a value of a builtin type that no complex number equals (CPython
        # compares them by identity); None is the same object as a complex | None that holds it
        o = b.t if a.t == COMPLEXC else a.t
        if o == "None":
            c = a if a.t == COMPLEXC else b
            return Val("false" if op == "==" else "true", "bool") if c.v in self.nn else self.ptr_cmp(op, c, Val("null", "None"))
        if o == "str" or o == "bytes" or is_list(o) or is_dict(o) or is_tuple(o) or is_vtuple(o) or is_set(o):
            return Val("false" if op == "==" else "true", "bool")
        mown = "__eq__" if op == "==" else "__ne__"
        custom = o in self.classes and any([mown in self.classes[ck].methods and not lib_source(self.classes[ck].methods[mown].node.line, self.libdir, "enum.py") for ck in self.cmp_kinds(o)])
        own = a.t != COMPLEXC and custom
        if self.enum_intlike(o) and not own:
            if a.t == COMPLEXC and a.v not in self.nn and custom:
                # A nonnull complex accepts the int payload first, but None has no
                # such comparison: the enum's reflected override must then run.
                return self.inherit_cmp(op, a, b)
            # an IntEnum's or IntFlag's member, an int in CPython, whose int.__eq__ leaves a
            # complex number to complex's: its int payload compares as an int does (lib/enum.py's
            # __eq__ takes no complex number); a member that may be None equals only None. (With
            # the member on the left, its class's own __eq__, or __ne__, answers instead: own;
            # with the complex number on the left, complex's own comparison takes any int.)
            ev = b if a.t == COMPLEXC else a
            cx = a if a.t == COMPLEXC else b
            if ev.v in self.nn:
                return self.complex_cmp(op, cx, self.mem_load(Val(self.fgep(ev, self.classes[o].fpos[" enum int"]), "&int")))
            lnull = self.label()
            lval = self.label()
            lend = self.label()
            ph = Ins("phi", "bool", "")
            self.cbr(self.ptr_cmp('==', ev, Val('null', 'None')).v, lnull, lval)
            self.place(lnull)
            self.incoming(ph, self.ptr_cmp(op, cx, Val('null', 'None')).v, self.cur)
            self.br(lend)
            self.place(lval)
            ecr = self.complex_cmp(op, cx, self.mem_load(Val(self.fgep(ev, self.classes[o].fpos[" enum int"]), "&int")))
            self.incoming(ph, ecr.v, self.cur)
            self.br(lend)
            self.place(lend)
            return Val(self.phi(ph), "bool")
        if o in self.classes and (self.classes[o].tag != 0 or self.cmp_declining(op, o, "")):
            # (an object of a class with subclasses, whose comparison methods its runtime class
            # decides, or whose method may decline: inherit_cmp reads that flag and
            # resumes the candidate order. complex's own __eq__ declines foreign objects.)
            return self.inherit_cmp(op, a, b)
        if o in self.classes:
            # an object of another class: complex's __eq__ (lib's, for dynamic Any values) declines
            # it, as CPython's returns NotImplemented, so the object's own __eq__ or __ne__ answers,
            # else identity (also between two None values)
            obj = b if a.t == COMPLEXC else a
            cx = a if a.t == COMPLEXC else b
            om = self.classes[o].methods
            if op == "!=" and "__ne__" in om and self.cmp_method(o, "__ne__", COMPLEXC) != "":
                return self.eqcall(om["__ne__"], False, obj, cx)
            if "__eq__" in om and self.cmp_method(o, "__eq__", COMPLEXC) != "":
                ceq = self.eqcall(om["__eq__"], True, obj, cx)
                return ceq if op == "==" else Val(self.scalar('xor', [Val(ceq.v, 'bool'), Val('true', 'bool')]), "bool")
            return self.ptr_cmp(op, a, b)
    if op in ["==", "!="] and (unopt(a.t) == BIG or unopt(b.t) == BIG) and self.big_union(b if unopt(a.t) == BIG else a):
        # Compare the active member with the original integer. A float may equal a number
        # outside int64, and testing None needs no integer conversion.
        return self.optcmp(op, a, b) if is_opt(a.t) or is_opt(b.t) else self.ucmp(op, a, b)
    if (a.t == BIGOPT or b.t == BIGOPT) and (op in ORDOP or op == "==" or op == "!=") and (self.isnum(unopt(a.t)) or unopt(a.t) == BIG) and (self.isnum(unopt(b.t)) or unopt(b.t) == BIG):
        return self.optcmp(op, a, b)  # (an int | None of a module that opts in: None, or its promoting int)
    if (a.t == BIG or b.t == BIG) and (is_sopt(a.t) or is_sopt(b.t)) and (op in ORDOP or op == "==" or op == "!="):
        # (a promoting int and a 64-bit int, float or bool | None: None, or its number compared
        # with the promoting int as it is, which may not fit 64 bits)
        return self.optcmp(op, a, b)
    if (a.t == BIGOPT or b.t == BIGOPT) and (op in ORDOP or op == "==" or op == "!=") and a.t != "None" and b.t != "None":
        # (with another type, an int | None of a module that opts in compares as the 64-bit int | None
        # it holds: bigints.py)
        a = self.big_opt_narrow(a)
        b = self.big_opt_narrow(b)
    if (a.t == BIG or b.t == BIG) and not ((op == "in" or op == "not in") and (is_tuple(b.t) or (unopt(b.t) in self.classes and unopt(b.t) != RANGEC) or is_gen(b.t))) and not (op in ICMP and (a.t in self.classes or b.t in self.classes)):
        # (promoting ints: bigints.py, a range's arithmetic too; the items of a tuple, an object or a
        # generator are compared below, and __contains__ takes x as its parameter does, as an
        # object's comparison methods do: cmp_method)
        return self.big_compare(op, a, b)
    if op in ["==", "!="] and a.t != b.t and (self.dyn_pairs() or object_lists(a.t, b.t)) and self.wider(a.t, b.t) == "" and not (self.ueq_type(a.t) and self.ueq_type(b.t)) and self.container_pair_type(a.t, b.t):
        # (also two lists of which one holds object values, where no module opts in: item by
        # item, as nothing else compares them there)
        return self.container_pair_eq(op, a, b)
    if (op == "==" or op == "!=") and (a.t == RANGEC) != (b.t == RANGEC):
        # a range and a value of a builtin type, which is never equal to a range (CPython compares
        # them by identity); None, or a value that may be None, may be the same as a range that is
        o = b.t if a.t == RANGEC else a.t
        if o in self.classes or o == "None" or is_opt(o) or is_union(o):
            if o not in self.classes and o != "None":
                self.err(f"comparing a range with {typestr(o)} is not supported")
        else:
            return Val("false" if op == "==" else "true", "bool")
    if (op == "==" or op == "!=") and (a.t == OBJECTC) != (b.t == OBJECTC):
        # object()'s object and a value of builtin types (numbers, str, bytes, containers, files,
        # generators, functions, exception classes, range objects and iterators), which is never
        # that object and whose __eq__ declines it: CPython compares them by identity. None, which
        # an object of a class type may be, is compared below; an object of a class but range's
        # and the iterators', also an exception, may have its own __eq__, which CPython would call
        w = b.t if a.t == OBJECTC else a.t
        o = unopt(w)
        if o != "None" and all(m != "" and m != "exc" and not m.startswith("rec[") and (m not in self.classes or m == RANGEC or m.startswith(ITERS + "$")) for m in (umembers(o) if is_union(o) else [o])):
            if not is_opt(w) and w not in self.classes:
                return Val("false" if op == "==" else "true", "bool")
            # (an object of a class type may be None, and so may the other: equal where both are)
            bothnone = Val(self.scalar('and', [self.ptr_cmp('==', a, Val('null', 'None')), self.ptr_cmp('==', b, Val('null', 'None'))]), "bool")
            return bothnone if op == "==" else Val(self.scalar('xor', [bothnone, Val('true', 'bool')]), "bool")
    if (op == "in" or op == "not in") and b.t == RANGEC:
        # x in a range object: arithmetic, as x in range(...) (an int | None that is None equals
        # no item)
        self.notnone(b, "TypeError: argument of type 'NoneType' is not iterable")
        nn = ""
        if a.t == BIGOPT:
            # (an int | None of a module that opts in, whose promoting int past 64 bits is in no range:
            # bigints.py)
            nn = self.ptr_cmp('!=', a, Val('null', 'None')).v
            a = self.big_opt_or(a, "0")
            nn = self.scalar('and', [Val(nn, "bool"), Val(self.big_fits([a]), "bool")])
            a = self.big_lo(a)
        elif is_sopt(a.t) and unopt(a.t) != "float":
            nn = self.ptr_cmp('!=', a, Val('null', 'None')).v
            a = Val(self.optint(a, "0"), "int")
        if a.t != "int" and a.t != "bool":
            self.err(f"'in' of a range needs an int, not {typestr(a.t)}")
        rf = self.range_fields(b)
        hit = self.rt("pys_range_has", "i64", [f"i64 {self.as_int(a).v}", f"i64 {rf[0]}", f"i64 {rf[1]}", f"i64 {rf[2]}"])
        if nn != "":
            hit = self.select(nn, Val(hit, "int"), Val("0", "int"))
        return self.num_cmp('!=' if op == 'in' else '==', Val(hit, "int"), Val('0', "int"))
    if op in ["==", "!=", "<", "<=", ">", ">="]:
        if op in ["==", "!="] and ((is_vtuple(unopt(a.t)) and is_tuple(b.t)) or (is_tuple(a.t) and is_vtuple(unopt(b.t)))) and self.wider(a.t, b.t) == "" and self.ueq_type(a.t) and self.ueq_type(b.t):
            # Equality need not coerce differently laid out tuple elements.
            r = self.rt("pys_eq_pair", "i64", ["i64 " + self.to_slot(a), "i64 " + self.to_slot(b), f"ptr {self.sconst(self.desc(a.t, '=='))}", f"ptr {self.sconst(self.desc(b.t, '=='))}"])
            return self.num_cmp("!=" if op == "==" else "==", Val(r, "int"), Val("0", "int"))
        if (op == "==" or op == "!=") and ((is_vtuple(a.t) and is_tuple(b.t) and BIG in b.t) or (is_tuple(a.t) and BIG in a.t and is_vtuple(b.t))):
            pass  # (a tuple of promoting ints and a tuple[T, ...]: item by item, compare())
        elif is_vtuple(unopt(a.t)) and is_tuple(b.t):
            b = self.coerce(b, unopt(a.t))
        elif is_tuple(a.t) and is_vtuple(unopt(b.t)):
            a = self.coerce(a, unopt(b.t))
    if (a.t == "dyn" and is_clsval(unopt(b.t))) or (b.t == "dyn" and is_clsval(unopt(a.t))):
        # (a class object and an Any value, where a module opts in to dynamic Any: as class boxes)
        a, b = self.dyn_box(a), self.dyn_box(b)
    if is_clsval(unopt(a.t)) and self.refl_builtin_class(b.t) != "":
        b = self.class_value_builtin(b)  # (a builtin class named beside a class object: its class object)
    elif is_clsval(unopt(b.t)) and self.refl_builtin_class(a.t) != "":
        a = self.class_value_builtin(a)
    if (op == "==" or op == "!=" or op == "is" or op == "is not") and (is_clsval(unopt(a.t)) or is_clsval(unopt(b.t))) and not self.class_value_asks(op, a, b):
        # (class objects of ordinary classes, by identity: class_values.py; before the objects'
        # comparisons, which only an object whose class defines __eq__ or __ne__ decides)
        return self.class_value_cmp(op, a, b)
    if op in ICMP and self.lenient and self.curfn.ll.startswith("@o."):
        # The generic object helpers must not treat a declared method as absent
        # just because its annotation or declaration cannot take this operand.
        # The concrete dispatcher preserves None and reflected-method priority,
        # and raises only when the unavailable method is actually selected.
        for lhs, rhs, symbol in [(a, b, op), (b, a, REFL.get(op, op))]:
            if lhs.t in self.classes:
                methods = self.classes[lhs.t].methods
                method = DUNDER[symbol]
                if symbol == "!=" and method not in methods and "__eq__" in methods:
                    method = "__eq__"
                if method in methods and self.cmp_method(lhs.t, method, rhs.t) == "":
                    return self.inherit_cmp(op, a, b)
    cxu = [x for x in [a, b] if is_union(unopt(x.t)) and COMPLEXC in umembers(unopt(x.t))]
    if (op == "==" or op == "!=") and len(cxu) > 0 and (any(self.enum_intlike(x.t) for x in [a, b]) or any(self.reference_union(x.t) for x in cxu)):
        # (an int-like enum member, an int in CPython, and a union holding complex numbers: member
        # by member, so that a complex member compares the int as complex_cmp does, which the
        # member's __eq__ in lib/enum.py does not; and complex | C, whose object compares as one
        # of C's does, also by inherit_cmp, rather than the union's box)
        return self.complex_ueq(op, a, b)
    if (op == "==" or op == "!=" or op in REFL) and ((a.t in self.classes and self.classes[a.t].tag != 0) or (b.t in self.classes and self.classes[b.t].tag != 0)):
        return self.inherit_cmp(op, a, b)
    if (op == "==" or op == "!=" or op in REFL) and self.cmp_declining(op, a.t, b.t):
        return self.inherit_cmp(op, a, b)  # (which reads whether the method returned NotImplemented)
    ka = self.exc_kinds(a.t) if op == "==" or op == "!=" or op in REFL else []
    kb = self.exc_kinds(b.t) if op == "==" or op == "!=" or op in REFL else []
    if (len(ka) > 1 or len(kb) > 1 or (a.t != b.t and len(ka) + len(kb) > 0)) and a.t != "exc" and b.t != "exc":
        # (objects of one exception class that has no subclass call its method as before; an
        # exception, of a builtin class, stays rejected: exc_eq)
        return self.inherit_cmp(op, a, b)
    if (op == "in" or op == "not in") and b.t in self.classes and self.classes[b.t].tag != 0:
        return self.inherit_contains(op, a, b)
    if (is_union(unopt(a.t)) or is_union(unopt(b.t))) and a.t != "None" and b.t != "None":
        if op in ["is", "is not"]:
            members = (umembers(unopt(a.t)) if is_union(unopt(a.t)) else [unopt(a.t)]) + (umembers(unopt(b.t)) if is_union(unopt(b.t)) else [unopt(b.t)])
            if all(is_list(t) or is_dict(t) or t in self.classes for t in members):
                return self.ucmp(op, a, b)  # compare original pointers under member-tag guards
            if self.uidentity(a.t, b.t):
                return self.ucmp(op, a, b)  # (... and a number or str is no object, list or dict)
        if (op == "==" or op == "!=") and self.ueq_type(a.t) and self.ueq_type(b.t):
            return self.uequal(op, a, b)
        if (op == "==" or op == "!=") and any([x.t == COMPLEXC or (is_union(unopt(x.t)) and COMPLEXC in umembers(unopt(x.t))) for x in [a, b]]):
            return self.complex_ueq(op, a, b)
        if op in ["<", "<=", ">", ">="] and not is_opt(a.t) and not is_opt(b.t) and self.uorders(a.t, b.t):
            return self.ucmp(op, a, b)  # (each member's ordering: union splitting)
        if op in ["<", "<=", ">", ">="] and self.uvalue_orders(a.t, b.t):
            return self.uorder(op, a, b)  # (a closed value union's: its members', or CPython's TypeError)
        if (op == "in" or op == "not in") and self.value_union(b.t) and (comparison_builtin(unopt(a.t)) != "" or self.value_union(a.t)):
            return self.ucontains(op, a, b)  # (in the list, dict or str it holds)
        # (a set's or dict's keys that are a union of classes compared by identity, of whose
        # members a's are: runtime.c compares the objects the boxes hold, #1452)
        kt = selem(b.t) if is_set(b.t) else targs(b.t)[0] if is_dict(b.t) else ""
        keyed = kt != "" and not is_opt(a.t) and self.key_union(kt) and all([m in umembers(kt) for m in (umembers(a.t) if is_union(a.t) else [a.t])])
        if not ((op == "in" or op == "not in") and (keyed or is_tuple(b.t) or is_vtuple(b.t) or (is_list(b.t) and is_union(unopt(self.rec_type(elem(b.t)))) and self.ueq_type(elem(b.t))))):
            self.err("comparing closed union values requires narrowing with isinstance() first")
    if (op == "in" or op == "not in") and is_kw(b.t):
        b = self.kw_list(b)  # (x in kwargs: among the names)
    bma = a.t.startswith("fn[m:") and self.is_iface(a.t[5 : a.t.rfind(".")])
    bmb = b.t.startswith("fn[m:") and self.is_iface(b.t[5 : b.t.rfind(".")])
    if (op == "==" or op == "!=") and ((bma and b.t != "None") or (bmb and a.t != "None")):
        # (a method read from a protocol value: conversions.py's coerce)
        self.err(f"'{op}' of {typestr(a.t if bma else b.t)} is not supported: {IFACE_BOUND}")
    if (op == "==" or op == "!=" or op == "is" or op == "is not") and is_callable(unopt(a.t)) and is_fn(b.t):
        b = self.coerce(b, unopt(a.t))  # (a function and a Callable: as Callables of one type)
    elif (op == "==" or op == "!=" or op == "is" or op == "is not") and is_fn(a.t) and is_callable(unopt(b.t)):
        a = self.coerce(a, unopt(b.t))
    if (op == "==" or op == "!=" or op == "is" or op == "is not") and is_callable(unopt(a.t)) and unopt(a.t) == unopt(b.t) and (is_opt(a.t) or is_opt(b.t)):
        # Callables that may be None: both are, or both hold one function (below)
        nula = self.ptr_cmp('==', a, Val('null', 'None')).v
        nulb = self.ptr_cmp('==', b, Val('null', 'None')).v
        lsome = self.label()
        ldone = self.label()
        cph = Ins("phi", "bool", "")
        self.incoming(cph, self.scalar('and', [Val(nula, 'bool'), Val(nulb, 'bool')]), self.cur)
        self.cbr(self.scalar('or', [Val(nula, 'bool'), Val(nulb, 'bool')]), ldone, lsome)
        self.place(lsome)
        rv = self.cmp2("==", Val(a.v, unopt(a.t)), Val(b.v, unopt(b.t)))
        self.incoming(cph, rv.v, self.cur)
        self.br(ldone)
        self.place(ldone)
        eqv = self.phi(cph)
        return Val(eqv if op == "==" or op == "is" else self.scalar('xor', [Val(eqv, 'bool'), Val('true', 'bool')]), "bool")
    if is_callable(a.t) and a.t == b.t and (op == "==" or op == "!=" or op == "is" or op == "is not"):
        # one function, as Callables of one type: the same code and the same env (a closure's)
        if op in ["==", "!="] and any(a.t in [ci.ftypes.get(n, "") for n in ci.fdefault] for ci in self.classes.values()):
            callback_equal = self.callback_dispatch(a, b, True)
            return callback_equal if op == "==" else Val(self.scalar("xor", [callback_equal, Val("true", "bool")]), "bool")
        ca = self.mload('%ptr', a.v)
        cb = self.mload('%ptr', b.v)
        ea = self.mload('%ptr', self.maddr('%ptr', f'{a.v}', '1', True))
        eb = self.mload('%ptr', self.maddr('%ptr', f'{b.v}', '1', True))
        both = self.scalar('and', [Val(self.scalar_cmp('eq', Val(ca, '%ptr'), Val(cb, '%ptr')), 'bool'), Val(self.scalar_cmp('eq', Val(ea, '%ptr'), Val(eb, '%ptr')), 'bool')])
        return Val(both if op == "==" or op == "is" else self.scalar('xor', [Val(both, 'bool'), Val('true', 'bool')]), "bool")
    if (is_fn(a.t) or is_fn(b.t)) and (op == "==" or op == "!=" or op == "is" or op == "is not"):
        # a function value is the function its type names: never None, and the same function as
        # another value of its type only (a closure, as the same def or lambda run once: its env)
        if a.t.startswith("fn[m:") and b.t.startswith("fn[m:"):
            ac = a.t[5 : a.t.rfind(".")]
            bc = b.t[5 : b.t.rfind(".")]
            am = a.t[a.t.rfind(".") + 1 : -1]
            bm = b.t[b.t.rfind(".") + 1 : -1]
            if ac in self.classes and bc in self.classes and self.classes[ac].tag != 0 and self.classes[bc].tag != 0 and (self.derives(ac, bc) or self.derives(bc, ac) or bc in self.classes[ac].overlaps):
                # (also of a primary base and a trait, which one object may be: its class's one
                # method either way, so equal where bound to that object)
                if op == "is" or op == "is not":
                    self.err(f"'{op}' between bound methods is not supported: CPython makes a new method object each time one is read (compare them with ==)")
                if am == bm:
                    return self.ptr_cmp('==' if op == '==' else '!=', a, b)
        if a.t == b.t and (a.t.startswith("fn[m:") or a.t.startswith("fn[d:")) and (op == "is" or op == "is not"):
            self.err(f"'{op}' between bound methods is not supported: CPython makes a new method object each time one is read (compare them with ==)")
        if a.t == b.t and (a.t.startswith("fn[c:") or a.t.startswith("fn[m:") or a.t.startswith("fn[d:")):
            # (bound methods of one method are equal where they are bound to one object)
            return self.ptr_cmp('==' if op == '==' or op == 'is' else '!=', a, b)
        same = a.t == b.t
        return Val("true" if same == (op == "==" or op == "is") else "false", "bool")
    if (op == "==" or op == "!=") and a.t == b.t and a.t == "file":
        # files compare by identity, as CPython's do
        return self.ptr_cmp('==' if op == '==' else '!=', a, b)
    xa = a.t == "exc" or (a.t in self.classes and self.classes[a.t].exc != "")
    xb = b.t == "exc" or (b.t in self.classes and self.classes[b.t].exc != "")
    if (op == "is" or op == "is not") and (xa or a.t == "opt[exc]") and (xb or b.t == "opt[exc]"):
        return self.ptr_cmp('==' if op == 'is' else '!=', self.exc_id(a), self.exc_id(b))
    if xa and xb and a.t != b.t and a.t in self.classes and b.t in self.classes and (op == "==" or op == "!="):
        # objects of exception classes with a base class in common: as objects of that base,
        # by identity (where a class they may be of has __eq__, see exc_kinds)
        cb = a.t
        while cb in self.classes and not self.derives(b.t, cb):
            cb = self.classes[cb].base
        if cb in self.classes:
            a = self.coerce(a, cb)
            b = self.coerce(b, cb)
    if xa and xb and (a.t != b.t or a.t == "exc") and (op == "==" or op == "!="):
        # exceptions, builtin or objects of exception classes of different classes: by identity
        # (an exception class's object is an exception of its own that each raise of it makes)
        if op == "==" or op == "!=":
            x = "an exception" if a.t == "exc" else f"an object of {short(a.t)}"
            y = "an exception" if b.t == "exc" else f"an object of {short(b.t)}"
            self.exc_eq("exc", "between exceptions" if a.t == b.t else f"between {x} and {y}")
        return self.ptr_cmp(op, self.exc_id(a), self.exc_id(b))
    if (op == "==" or op == "!=") and (unopt(a.t) == "exctype" or unopt(b.t) == "exctype"):
        # class objects of exception classes: by identity (each class has one), and never equal
        # to a value of another type (but None, which a class object that may be None is)
        o = b.t if unopt(a.t) == "exctype" else a.t
        if unopt(o) == "exctype" or o == "None":
            return self.ptr_cmp(op, a, b)
        if o in self.classes or is_union(unopt(o)):
            self.err(f"comparing an exception class with {typestr(o)} is not supported")
        return Val("false" if op == "==" else "true", "bool")
    if op == "is" or op == "is not":
        if (a.t == "None") != (b.t == "None") and (not self.isref(a.t) or not self.isref(b.t)):
            # a number or bool is never None
            return Val("false" if op == "is" else "true", "bool")
        if a.t == "bool" and b.t == "bool":
            # (x is True: a bool is one of CPython's two objects True and False)
            return Val(self.scalar_cmp('eq' if op == 'is' else 'ne', Val(a.v, 'bool'), Val(b.v, 'bool')), "bool")
        if (a.t in self.classes and b.t != "None" and not self.isref(b.t)) or (b.t in self.classes and a.t != "None" and not self.isref(a.t)):
            # a number or bool (or one that may be None) is never an object of a class: x is
            # _MISSING, a sentinel default's test, where x was given an int
            return Val("false" if op == "is" else "true", "bool")
        if (a.t in self.classes and is_sopt(b.t)) or (b.t in self.classes and is_sopt(a.t)):
            # nor is one that may be None, but where both are None (an object of a class may be):
            # x is _MISSING, of an x: int | None
            bothnone = Val(self.scalar('and', [self.ptr_cmp('==', a, Val('null', 'None')), self.ptr_cmp('==', b, Val('null', 'None'))]), "bool")
            return bothnone if op == "is" else Val(self.scalar('xor', [bothnone, Val('true', 'bool')]), "bool")
        if not self.isref(a.t) or not self.isref(b.t) or (is_sopt(a.t) and b.t != "None") or (is_sopt(b.t) and a.t != "None"):
            self.err("'is' is only supported for objects and None")
        return self.ptr_cmp('==' if op == 'is' else '!=', a, b)
    du = self.dunder(op, a, b)
    if du.t != "":
        return du
    if (op == "in" or op == "not in") and is_opt(b.t):
        b = self.unwrap(b, "TypeError: argument of type 'NoneType' is not iterable")
    if (op == "in" or op == "not in") and b.t in self.nts and "__contains__" not in self.classes[b.t].methods:
        self.notnone(b, "TypeError: argument of type 'NoneType' is not iterable")
        b = self.ntup(b, True)  # (tuple's __contains__)
    if (op == "in" or op == "not in") and b.t in self.classes:
        # x in o: o.__contains__(x), true as its result is; else x is among what o's __iter__
        # steps through
        if "__contains__" not in self.classes[b.t].methods:
            if self.is_iface(b.t):
                # (a value of an interface: its object is asked first, whose class may have a
                # test of its own, a str's or a __contains__: interfaces.py)
                im = self.iface_member(op, a, b)
                if im.t != "":
                    return im
            b = self.obj_iterator(b, "TypeError: argument of type 'NoneType' is not iterable", f"argument of type '{tname(b.t)}' is not iterable")
            if not is_list(b.t) and not is_gen(b.t):
                return self.iter_in(op, a, b)
            if is_list(b.t) and a.t == BIG:
                return self.cmp2(op, a, b)  # (a list's items: as big_compare finds a promoting int among them)
        else:
            self.notnone(b, "TypeError: argument of type 'NoneType' is not iterable")
            r = self.truth(self.protocol(b, "__contains__", [a]))
            return Val(r if op == "in" else self.scalar('xor', [Val(r, 'bool'), Val('true', 'bool')]), "bool")
    if (op == "in" or op == "not in") and is_gen(b.t):
        r = self.gen_contains(a, b).v  # (x in g: it runs until an item equals x)
        return Val(r if op == "in" else self.scalar('xor', [Val(r, 'bool'), Val('true', 'bool')]), "bool")
    if (op == "in" or op == "not in") and b.t == "str":
        a = self.unwrap(a, "TypeError: 'in <string>' requires string as left operand, not NoneType")
    if (op == "in" or op == "not in") and a.t == "None" and ((is_dict(b.t) and targs(b.t)[0] not in self.classes and targs(b.t)[0] != "dyn" and not self.key_union(targs(b.t)[0]) and not none_key(targs(b.t)[0])) or (is_set(b.t) and selem(b.t) not in self.classes and selem(b.t) != "dyn" and not self.key_union(selem(b.t)) and not none_key(selem(b.t))) or (is_list(b.t) and (self.optional(elem(b.t)) == "" or self.isnum(elem(b.t))) and elem(b.t) not in self.classes)):
        return Val("false" if op == "in" else "true", "bool")  # None is no key of a dict (no element of a set) but an object's or a union of classes', and no number
    kt = targs(b.t)[0] if is_dict(b.t) else selem(b.t) if is_set(b.t) else ""
    if (op == "in" or op == "not in") and is_opt(a.t) and ((kt != "" and (unopt(a.t) == kt or (is_sopt(a.t) and bool_for_int(unopt(a.t), kt)) or (a.t == BIGOPT and kt == "int"))) or (is_sopt(a.t) and is_list(b.t) and (unopt(a.t) == elem(b.t) or self.isnum(elem(b.t))))):
        # None is no key of the dict (and no int of a list[int]); a promoting int's search is exact (bigints.py)
        nn = self.ptr_cmp('!=', a, Val('null', 'None')).v
        e0 = self.cur
        l1 = self.label()
        l2 = self.label()
        self.cbr(nn, l1, l2)
        self.place(l1)
        hv = self.cmp2("in", self.deref(a), b)
        e1 = self.cur
        self.br(l2)
        self.place(l2)
        ph = Ins("phi", "bool", "")
        self.incoming(ph, "false", e0)
        self.incoming(ph, hv.v, e1)
        hv = Val(self.phi(ph), "bool")
        return hv if op == "in" else Val(self.scalar('xor', [Val(hv.v, 'bool'), Val('true', 'bool')]), "bool")
    if (op == "in" or op == "not in") and is_tuple(b.t):
        # CPython: for each item in order, item is x or item == x; stop at the first match
        lend = self.label()
        ph = Ins("phi", "bool", "")
        for i in range(len(targs(b.t))):
            self.titem_eq(self.tget(b, i), a, lend, ph, "true")
        self.incoming(ph, "false", self.cur)
        self.br(lend)
        self.place(lend)
        r = self.phi(ph)
        return Val(r if op == "in" else self.scalar('xor', [Val(r, 'bool'), Val('true', 'bool')]), "bool")
    if (op == "in" or op == "not in") and is_vtuple(b.t):
        # (a tuple of runtime length: its items in the same order, compared the same way, as
        # tuple.index() compares them: vtuple_scan)
        needle = Val(a.v, a.t).identity(a)
        if self.list_id_kind(self.ctype("list", [targs(b.t)[0]])) != 0 and numeric_identity(needle.t):
            needle.idfrom = self.dyn_id_box(needle).v
        found = self.vtuple_scan(b, needle, [Val("0", "int"), Val(self.mload('int', b.v), "int")], "in")
        return found if op == "in" else Val(self.scalar('xor', [found, Val('true', 'bool')]), "bool")
    if op == "in" or op == "not in":
        r = ""
        if b.t == "str":
            r = self.rt("pys_str_contains", "i64", [f"ptr {b.v}", f"ptr {self.coerce(a, 'str').v}"])
        elif b.t == "bytes" and (a.t == "int" or a.t == "bool"):
            r = self.rt("pys_bytes_has", "i64", [f"ptr {b.v}", f"i64 {self.as_int(a).v}"])  # (a byte's value)
        elif b.t == "bytes" and a.t == "bytes":
            r = self.rt("pys_bytes_contains", "i64", [f"ptr {b.v}", f"ptr {a.v}"])
        elif b.t == "bytes":
            self.err(f"a bytes-like object is required, not '{tname(a.t)}'")
        elif is_list(b.t):
            if self.list_id_kind(b.t) != 0 and (numeric_identity(a.t) or a.t in ["bool", "None", "dyn"]):
                found = self.list_find(b, a, "find")
                return self.num_cmp(">=" if op == "in" else "<", found, Val("0", "int"))
            if a.t == "dyn" and scan and self.list_object_searchable(b.t):
                # (an object's value, of any type: each item compared with it, list_scan; not
                # where the list is d.keys() or d.items() written in the test, dict_view_has)
                return object_in(self, op, a, b, None)
            if a.t != elem(b.t) and (is_list(a.t) or is_dict(a.t) or is_tuple(a.t)) and self.numeric_comparable(a.t, elem(b.t)):
                # A read-only search can compare the two item layouts directly;
                # coercing the needle would wrongly widen mutable containers.
                # (a tuple of promoting ints by its own descriptor, desc's J, which reads it as it is)
                r = self.rt("pys_list_find_pair", "i64", [f"ptr {b.v}", "i64 " + self.to_slot(a, True), f"ptr {self.sconst(self.desc(held(elem(b.t)), '=='))}", f"ptr {self.sconst(self.desc(a.t, '=='))}"])
                return self.num_cmp(">=" if op == "in" else "<", Val(r, "int"), Val("0", "int"))
            if a.t == "float" and elem(b.t) == "int" and int_lists():
                # (an int past 64 bits may equal it: bigints.py)
                return self.num_cmp(">=" if op == "in" else "<", self.big_list_find(b, a, 0, "0", "0"), Val("0", "int"))
            ok = "true"
            if self.isnum(a.t) and self.isnum(unopt(elem(b.t))) and a.t != unopt(elem(b.t)):
                nk = self.numkey(a, unopt(elem(b.t)))  # (1 in [1.0]: the item that equals it)
                a = Val(nk[0], unopt(elem(b.t)))
                ok = nk[1]
            et = a.t if is_opt(a.t) and unopt(a.t) == elem(b.t) else elem(b.t)  # (None is in no list[T])
            if is_union(unopt(self.rec_type(elem(b.t)))) and self.ueq_type(elem(b.t)) and a.t != "dyn":
                # (an Any value is converted to the item type, as for other lists: the union's
                # descriptor then reads it as an item, where joined to the union it would be read
                # as a union's box, which it is not: #2052)
                et = self.union_type([elem(b.t), a.t])
            if a.t == "None" and elem(b.t) not in self.classes and self.optional(elem(b.t)) != "" and not self.isnum(elem(b.t)):
                et = self.optional(elem(b.t))
            s = self.to_slot(self.search_hold(a, et, elem(b.t)))  # (a tuple of ints as the list holds it, also one that may be None: bigints.py)
            self.exc_eq(et)
            r = self.rt("pys_list_find", "i64", [f"ptr {b.v}", f"i64 {s}", f"ptr {self.sconst(self.desc(search_type(elem(b.t), et), '=='))}"])
            r = self.scalar('add', [Val(r, 'int'), Val('1', 'int')])
            if ok != "true":
                r = self.select(ok, Val(r, "int"), Val("0", "int"))
        elif is_dict(b.t):
            if targs(b.t)[0] == "int" and a.t == "dyn":
                return self.num_cmp(">=" if op == "in" else "<", Val(self.int_key_entry(b, a), "int"), Val("0", "int"))
            if targs(b.t)[0] == "dyn" and a.t == "int":
                r = self.int_any_lookup(b, a, False)
            else:
                s = self.to_slot(self.dkey(a, targs(b.t)[0]))
                r = self.rt("pys_dict_has", "i64", [f"ptr {b.v}", f"i64 {s}"], self.key_fx(targs(b.t)[0]))
        elif is_set(b.t):
            if selem(b.t) == "int" and a.t == "dyn":
                return self.num_cmp(">=" if op == "in" else "<", Val(self.int_key_entry(b, a), "int"), Val("0", "int"))
            if a.t == "dyn" and selem(b.t) in ["str", "float", "bytes"]:
                # (a set held in Any, which CPython looks up as the frozenset of its items: no str,
                # float or bytes key, where dkey would hash it and raise its unhashable TypeError)
                isset = self.label()
                other = self.label()
                end = self.label()
                ph = Ins("phi", "int", "")
                self.cbr(self.dyn_test(a, ["set[dyn]"]), isset, other)
                self.place(isset)
                self.incoming(ph, "0", self.cur)
                self.br(end)
                self.place(other)
                s = self.to_slot(self.dkey(a, selem(b.t)))
                self.incoming(ph, self.rt("pys_set_has", "i64", [f"ptr {b.v}", f"i64 {s}"], self.key_fx(selem(b.t))), self.cur)
                self.br(end)
                self.place(end)
                return self.num_cmp('!=' if op == 'in' else '==', Val(self.phi(ph), "int"), Val('0', "int"))
            s = self.to_slot(self.dkey(a, selem(b.t)))
            r = self.rt("pys_set_has", "i64", [f"ptr {b.v}", f"i64 {s}"], self.key_fx(selem(b.t)))
        else:
            self.err(f"'in' is not supported for {b.t}")
        return self.num_cmp('!=' if op == 'in' else '==', Val(r, "int"), Val('0', "int"))
    if (is_sopt(a.t) or is_sopt(b.t)) and self.isnum(unopt(a.t)) and self.isnum(unopt(b.t)):
        return self.optcmp(op, a, b)
    if self.isnum(a.t) and self.isnum(b.t):
        if a.t != "float" and b.t != "float":
            return self.num_cmp(op, self.as_int(a), self.as_int(b))
        if a.t == "float" and b.t == "float":
            return self.num_cmp(op, a, b)
        # int against float: exact, as CPython compares them (double rounding would not be)
        iv = self.as_int(b if a.t == "float" else a)
        if not iv.v.startswith("%") and -9007199254740992 <= int(iv.v) <= 9007199254740992:
            return self.num_cmp(op, self.as_float(a), self.as_float(b))
        fv = a if a.t == "float" else b
        r = self.rt("pys_cmp_if", "i64", [f"i64 {iv.v}", f"double {fv.v}"])
        if a.t == "float":
            r = self.select(self.num_cmp('==', Val(r, "int"), Val('2', "int")).v, Val("2", "int"), Val(self.scalar('sub', [Val('0', 'int'), Val(r, 'int')]), "int"))
        # cmp_if returns -1, 0, 1, or 2 for unordered (NaN). Unsigned <= 1
        # excludes both -1 and 2 for >=; signed <= 0 keeps -1 and 0 for <=.
        if op == ">=":
            return self.int_ucmp("<=", Val(r, "int"), Val("1", "int"))
        if op == "<" or op == ">":
            return self.num_cmp("==", Val(r, "int"), Val("-1" if op == "<" else "1", "int"))
        return self.num_cmp(op, Val(r, "int"), Val("0", "int"))
    if is_set(a.t) and is_set(b.t) and op in ICMP:
        # subsets and equality (a set equals a frozenset of its elements)
        if self.wider(selem(a.t), selem(b.t)) == "":
            if op in ["==", "!="] and disjoint_sets(a.t, b.t):
                # Disjoint builtin key domains can only share the empty set.
                # Read lengths after both operands ran; never probe one layout
                # with another layout's keys, even when their hashes collide.
                sets_empty = [self.num_cmp("==", Val(self.mload("int", v.v), "int"), Val("0", "int")) for v in [a, b]]
                sets_equal = Val(self.scalar("and", sets_empty), "bool")
                return sets_equal if op == "==" else Val(self.scalar("xor", [sets_equal, Val("true", "bool")]), "bool")
            self.err(f"cannot compare {typestr(a.t)} {op} {typestr(b.t)}")
        ab = self.set_pair(a, b, self.wider(selem(a.t), selem(b.t)))  # (a set[str] and a set[str | None]: tables of one kind)
        r = self.rt("pys_set_cmp", "i64", [f"ptr {ab[0].v}", f"ptr {ab[1].v}", f"i64 {ORDOP[op] if op in ORDOP else 4 if op == '==' else 5}"], self.key_fx(selem(a.t)) + self.key_fx(selem(b.t)))
        return self.num_cmp('!=', Val(r, "int"), Val('0', "int"))
    eq = op == "==" or op == "!="
    if eq and (a.t == "None") != (b.t == "None") and self.isnum(a.t if b.t == "None" else b.t):
        return Val("false" if op == "==" else "true", "bool")  # a number or bool never equals None
    if eq and (a.t == "None" or b.t == "None" or (a.t == b.t and a.t in self.classes)) and self.isref(a.t) and self.isref(b.t):
        if a.t == "exc" or b.t == "exc":
            self.exc_eq("exc", "between an exception and None")
        return self.ptr_cmp(op, a, b)
    if op in ORDOP and is_tuple(a.t) and is_tuple(b.t) and len(targs(a.t)) != len(targs(b.t)):
        return self.tuple_order(op, a, b)  # (of different lengths, which no one tuple type holds)
    if (is_tuple(unopt(a.t)) and BIG in a.t) or (is_tuple(unopt(b.t)) and BIG in b.t):
        if is_opt(a.t) or is_opt(b.t):
            # Optional tuple container reads keep the tuple's promoting layout.
            # Test None before comparing the same nonnull tuple values below.
            return self.optcmp(op, a, b)
        # a tuple of promoting ints: runtime.c's walks read its items (desc's J) where both are
        # builtin value trees (bigints.big_tree), as they compare tuples of 64-bit ints, and the
        # others are compared item by item here; a tuple[T, ...] holds 64-bit ints, as which the
        # other compares
        tree = big_tree(a.t) and big_tree(b.t)
        if op in ORDOP and is_tuple(a.t) and is_tuple(b.t):
            if tree and a.t == b.t:
                r = self.rt("pys_cmpop", "i64", [f"i64 {self.to_slot(a, True)}", f"i64 {self.to_slot(b, True)}", f"ptr {self.sconst(self.desc(a.t, op))}", f"i64 {ORDOP[op]}"])
                return self.num_cmp('!=', Val(r, "int"), Val('0', "int"))
            return self.tuple_order(op, a, b)
        if eq and (is_tuple(a.t) or is_vtuple(a.t)) and (is_tuple(b.t) or is_vtuple(b.t)):
            if tree and a.t == b.t:
                r = self.rt("pys_eq", "i64", [f"i64 {self.to_slot(a, True)}", f"i64 {self.to_slot(b, True)}", f"ptr {self.sconst(self.desc(a.t, '=='))}"])
                return self.num_cmp('!=' if op == '==' else '==', Val(r, "int"), Val('0', "int"))
            if tree:
                r = self.rt("pys_eq_pair", "i64", [f"i64 {self.to_slot(a, True)}", f"i64 {self.to_slot(b, True)}", f"ptr {self.sconst(self.desc(a.t, '=='))}", f"ptr {self.sconst(self.desc(b.t, '=='))}"])
                return self.num_cmp('!=' if op == '==' else '==', Val(r, "int"), Val('0', "int"))
            return self.tuple_pair_eq(op, a, b)
        a = self.big_tuple_narrow(a) if is_tuple(a.t) and BIG in a.t else a
        b = self.big_tuple_narrow(b) if is_tuple(b.t) and BIG in b.t else b
    # T and T | None (also as items): None == None, None == x is False, and None < x raises
    ct = self.wider(a.t, b.t)
    if eq and ct == "" and self.ueq_type(a.t) and self.ueq_type(b.t):
        # Equality reads closed builtin value trees using their own descriptors.
        # Different item types still permit equal empty containers, and matching
        # numeric leaves compare exactly without changing either stored layout.
        r = self.rt("pys_eq_pair", "i64", ["i64 " + self.to_slot(a), "i64 " + self.to_slot(b), f"ptr {self.sconst(self.desc(a.t, '=='))}", f"ptr {self.sconst(self.desc(b.t, '=='))}"])
        return self.num_cmp("!=" if op == "==" else "==", Val(r, "int"), Val("0", "int"))
    # NamedTuple items use tuple-value semantics, not ordinary object dispatch.
    # Keep their existing common-layout path until a paired tuple adapter exists.
    if eq and ct == "" and is_list(a.t) and is_list(b.t) and (self.dyn_policy(self.line) or object_lists(a.t, b.t)) and all(elem(v.t) not in self.nts and (elem(v.t) in self.classes or elem(v.t) in ["dyn", "int", "float", "bool", "str", "bytes", "None"]) for v in [a, b]) and not ("dyn" in [elem(a.t), elem(b.t)] and "bytes" in [elem(a.t), elem(b.t)]):
        return self.list_pair_eq(op, a, b)
    if ct == "" and self.boxwider(a.t, b.t) != "":
        # a tuple with an int where the other's item may be None: compared as a new tuple of boxes
        ct = self.boxwider(a.t, b.t)
        a = self.boxto(a, ct)
        b = self.boxto(b, ct)
    u = unopt(ct)
    if ct != "" and (u == "str" or u == "bytes" or is_list(u) or is_tuple(u) or is_vtuple(u) or (eq and is_dict(u)) or is_set(u) or u == "exc"):
        self.exc_eq(ct)
        d = f"ptr {self.sconst(self.desc(ct, '==' if eq else op))}"
        sa = self.to_slot(a)
        sb = self.to_slot(b)
        if eq:
            r = self.rt("pys_eq", "i64", [f"i64 {sa}", f"i64 {sb}", d])
            return self.num_cmp('!=' if op == '==' else '==', Val(r, "int"), Val('0', "int"))
        if STRICT[0] and (is_opt(a.t) or is_opt(b.t)):
            # (check --strict: driver.strict_diags; the runtime's comparison raises for an
            # operand that is None, with the message of the first that may be)
            first = f"'{op}' not supported between instances of 'NoneType' and '{tname(unopt(b.t))}'" if is_opt(a.t) else f"'{op}' not supported between instances of '{tname(unopt(a.t))}' and 'NoneType'"
            NONEUSES[stub_key(self.line, "TypeError: ?" + first)] = True
        r = self.rt("pys_cmpop", "i64", [f"i64 {sa}", f"i64 {sb}", d, f"i64 {ORDOP[op]}"])
        return self.num_cmp('!=', Val(r, "int"), Val('0', "int"))
    if eq and self.object_eq(a.t, b.t):
        # (an object of a class of the program and another such object or a value of a builtin
        # type, which no rule above compares: as an object of a class with subclasses is compared)
        return self.inherit_cmp(op, a, b)
    if op in ORDOP and is_dict(a.t) and is_dict(b.t) and self.lenient and self.curfn.ll.startswith("@o."):
        # A descriptor registers ordering beside equality, even for a dict family. Its
        # unused ordering callback must compile; an actual ordering raises Python's error.
        self.raise_("TypeError", self.sconst(f"'{op}' not supported between instances of 'dict' and 'dict'"))
        return Val("false", "bool")
    if eq and is_dict(a.t) and is_dict(b.t) and dyn_dict_pair(self, a.t, b.t):
        # (a dict of Any items and a typed dict whose items an Any value's dict can hold, a
        # dict[str, C] of a class's objects, which no rule above compares: item by item, each in
        # its own layout, as CPython's dict_equal compares them, and as dyn_dict_compare does)
        return self.dict_pair_eq(op, Val(a.v, self.rec_type(a.t)), Val(b.v, self.rec_type(b.t)))
    x = "an exception" if a.t == "exc" else "object" if a.t == OBJECTC else "int" if a.t == BIG else "bytearray" if a.t == BYTEARRAYC else a.t
    y = "an exception" if b.t == "exc" else "object" if b.t == OBJECTC else "int" if b.t == BIG else "bytearray" if b.t == BYTEARRAYC else b.t
    self.err(f"cannot compare {x} {op} {y}")
    return a

def object_lists(a: str, b: str) -> bool:
    # are a and b lists (or lists that may be None) of which one holds Any values
    return is_list(unopt(a)) and is_list(unopt(b)) and (holds_dyn(a) or holds_dyn(b))


def gen_container_pair_type(self, a: str, b: str) -> bool:
    # Native container trees with callback-bearing leaves. Each node retains
    # its own item layout; unlike the closed-builtin descriptor walker this
    # path can execute user code and reload mutable container state afterwards.
    return comparison_container_pair(a, b, self.classes, self.nts)


def gen_pair_item_eq(self, a: Val, b: Val, hit: str) -> None:
    # A class slot may hold None. Preserve the native comparison's nullable
    # dispatch, and identity before equality, at every depth in the tree.
    if (a.t in self.classes or b.t in self.classes) and a.t != "dyn" and b.t != "dyn":
        if self.isref(a.t) and self.isref(b.t):
            compare = self.label()
            self.cbr(self.ptr_cmp("==", a, b).v, hit, compare)
            self.place(compare)
        miss = self.label()
        self.cbr(self.inherit_cmp("==", a, b).v, hit, miss)
        self.place(miss)
    else:
        self.titem_eq(a, b, hit, None, "")


def gen_container_pair_eq(self, op: str, a: Val, b: Val) -> Val:
    if is_opt(a.t) or is_opt(b.t):
        some = self.label()
        end = self.label()
        ph = Ins("phi", "bool", "")
        na = self.ptr_cmp("==", a, Val("null", "None"))
        nb = self.ptr_cmp("==", b, Val("null", "None"))
        self.incoming(ph, self.scalar("and", [na, nb]), self.cur)
        self.cbr(self.scalar("or", [na, nb]), end, some)
        self.place(some)
        r = self.container_pair_eq("==", Val(a.v, unopt(a.t)), Val(b.v, unopt(b.t)))
        self.incoming(ph, r.v, self.cur)
        self.br(end)
        self.place(end)
        value = Val(self.phi(ph), "bool")
        return value if op == "==" else Val(self.scalar("xor", [value, Val("true", "bool")]), "bool")
    if is_list(a.t):
        return self.list_pair_eq(op, a, b)
    if is_dict(a.t):
        return self.dict_pair_eq(op, a, b)
    return self.tuple_pair_eq(op, a, b)


def gen_list_pair_eq(self, op: str, a: Val, b: Val) -> Val:
    # Different list layouts retain their own storage. As list_richcompare,
    # compare identity before equality and reload both lengths after user code:
    # an element callback can clear, extend or replace either source list.
    at = elem(a.t)
    bt = elem(b.t)
    pick = self.cmp_pick("==", at, bt)
    if len(pick) > 0:
        lt = at if pick[0] == "a" else bt
        rt = bt if pick[0] == "a" else at
        if self.cmp_method(lt, pick[1], rt) == "":
            self.err(f"cannot compare {typestr(a.t)} == {typestr(b.t)}: {typestr(lt)}.{pick[1]} cannot take {typestr(rt)}")
    index = self.alloca("int", "")
    self.mstore("int", "0", index)
    head = self.label()
    body = self.label()
    step = self.label()
    finish = self.label()
    end = self.label()
    result = Ins("phi", "bool", "")
    self.incoming(result, "false", self.cur)
    self.cbr(self.num_cmp("==", Val(self.mload("int", a.v), "int"), Val(self.mload("int", b.v), "int")).v, head, end)
    self.place(head)
    i = Val(self.mload("int", index), "int")
    ax = self.num_cmp("<", i, Val(self.mload("int", a.v), "int"))
    bx = self.num_cmp("<", i, Val(self.mload("int", b.v), "int"))
    self.cbr(self.scalar("and", [ax, bx]), body, finish)
    self.place(body)
    x = self.list_item(a, i, True)
    y = self.list_item(b, i, True)
    self.pair_item_eq(x, y, step)
    self.br(finish)
    self.place(step)
    self.mstore("int", self.scalar("add", [i, Val("1", "int")]), index)
    self.br(head)
    self.place(finish)
    alen = Val(self.mload("int", a.v), "int")
    blen = Val(self.mload("int", b.v), "int")
    exhausted = Val(self.scalar("or", [self.num_cmp(">=", i, alen), self.num_cmp(">=", i, blen)]), "bool")
    equal = self.scalar("and", [exhausted, self.num_cmp("==", alen, blen)])
    self.incoming(result, equal, self.cur)
    self.br(end)
    self.place(end)
    value = Val(self.phi(result), "bool")
    return value if op == "==" else Val(self.scalar("xor", [value, Val("true", "bool")]), "bool")


def gen_tuple_pair_eq(self, op: str, a: Val, b: Val) -> Val:
    # Tuple equality, unlike list equality, compares the shared prefix even
    # when lengths differ. Those element callbacks and exceptions still run.
    ax = targs(a.t)
    bx = targs(b.t)
    end = self.label()
    finish = self.label()
    result = Ins("phi", "bool", "")
    alen = Val(str(len(ax)), "int") if is_tuple(a.t) else Val(self.mload("int", a.v), "int")
    blen = Val(str(len(bx)), "int") if is_tuple(b.t) else Val(self.mload("int", b.v), "int")
    if is_tuple(a.t) or is_tuple(b.t):
        count = min(len(ax), len(bx)) if is_tuple(a.t) and is_tuple(b.t) else len(ax) if is_tuple(a.t) else len(bx)
        for i in range(count):
            if is_vtuple(a.t) or is_vtuple(b.t):
                item = self.label()
                self.cbr(self.num_cmp("<", Val(str(i), "int"), alen if is_vtuple(a.t) else blen).v, item, finish)
                self.place(item)
            x = self.tget(a, i) if is_tuple(a.t) else self.vtuple_item(a, Val(str(i), "int"))
            y = self.tget(b, i) if is_tuple(b.t) else self.vtuple_item(b, Val(str(i), "int"))
            step = self.label()
            self.pair_item_eq(x, y, step)
            self.incoming(result, "false", self.cur)
            self.br(end)
            self.place(step)
        self.br(finish)
    else:
        index = self.alloca("int", "")
        self.mstore("int", "0", index)
        head = self.label()
        item = self.label()
        step = self.label()
        self.br(head)
        self.place(head)
        position = Val(self.mload("int", index), "int")
        self.cbr(self.scalar("and", [self.num_cmp("<", position, alen), self.num_cmp("<", position, blen)]), item, finish)
        self.place(item)
        x = self.vtuple_item(a, position)
        y = self.vtuple_item(b, position)
        self.pair_item_eq(x, y, step)
        self.incoming(result, "false", self.cur)
        self.br(end)
        self.place(step)
        self.mstore("int", self.scalar("add", [position, Val("1", "int")]), index)
        self.br(head)
    self.place(finish)
    self.incoming(result, self.num_cmp("==", alen, blen).v, self.cur)
    self.br(end)
    self.place(end)
    value = Val(self.phi(result), "bool")
    return value if op == "==" else Val(self.scalar("xor", [value, Val("true", "bool")]), "bool")


def gen_dict_pair_eq(self, op: str, a: Val, b: Val) -> Val:
    # Keep the source value alive before key lookup: a key callback may clear
    # its dictionary. Matching layouts use stored hashes and the runtime's
    # mutation-safe lookup. Values retain their actual, separate layouts.
    ax = targs(a.t)
    bx = targs(b.t)
    index = self.alloca("int", "")
    self.mstore("int", "0", index)
    head = self.label()
    item = self.label()
    compare = self.label()
    step = self.label()
    miss = self.label()
    finish = self.label()
    end = self.label()
    result = Ins("phi", "bool", "")
    self.incoming(result, "false", self.cur)
    self.cbr(self.num_cmp("==", Val(self.mload("int", a.v), "int"), Val(self.mload("int", b.v), "int")).v, head, end)
    self.place(head)
    e = Val(self.rt("pys_dict_eq_next", "i64", [f"ptr {a.v}", f"i64 {self.mload('int', index)}"]), "int")
    self.cbr(self.num_cmp(">=", e, Val("0", "int")).v, item, finish)
    self.place(item)
    x = self.dict_value(a, e.v, True)  # compare the held value without a fixed-width read
    if ax[0] == bx[0]:
        match = Val(self.rt("pys_dict_eq_find", "i64", [f"ptr {b.v}", f"ptr {a.v}", f"i64 {e.v}"], self.key_fx(ax[0])), "int")
    else:
        pair = bx[0] + "|" + ax[0]
        key = "pairkey." + str(len(self.dynfns))
        for old in self.dynkeys:
            if old.startswith("pairkey.") and self.dynkeys[old] == pair:
                key = old
                break
        f = self.dyn_dispatcher(key, ["int", "int", "int", "int", "int"], "int", pair)
        self.called[f.ll] = True
        match = Val(self.rt("pys_dict_eq_pair_find", "i64", [f"ptr {b.v}", f"ptr {a.v}", f"i64 {e.v}", f"ptr {f.ll}"]), "int")
    self.cbr(self.num_cmp(">=", match, Val("0", "int")).v, compare, miss)
    self.place(compare)
    y = self.dict_value(b, match.v, True)
    self.pair_item_eq(x, y, step)
    self.br(miss)
    self.place(step)
    self.mstore("int", self.scalar("add", [e, Val("1", "int")]), index)
    self.br(head)
    self.place(miss)
    self.incoming(result, "false", self.cur)
    self.br(end)
    self.place(finish)
    self.incoming(result, "true", self.cur)
    self.br(end)
    self.place(end)
    value = Val(self.phi(result), "bool")
    return value if op == "==" else Val(self.scalar("xor", [value, Val("true", "bool")]), "bool")


def gen_dict_view(self, n: Node) -> str:
    # "keys" or "items" where n is d.keys() or d.items() of a dict display or of a variable
    # or field d whose static type is a dict (not one that may be None): else "". Those views
    # stay lists elsewhere (docs/language/compatibility.md); here they test and compare as
    # CPython's views do. Making the view later than d runs changes nothing: it has no effect
    if n.kind != "call" or len(n.kids) != 1 or n.kids[0].kind != "attr" or (n.kids[0].s != "keys" and n.kids[0].s != "items"):
        return ""
    d = n.kids[0].kids[0]
    return n.kids[0].s if (d.kind == "dict" and len(d.kids) > 0) or d.kind == "dictcomp" or is_dict(self.probe_type(d)) else ""


def gen_dict_view_has(self, op: str, view: str, a: Val, n: Node) -> Val:
    # x in d.keys() looks x up in dict n, as CPython's dictkeys_contains does, where x has
    # the dict's key type; (k, v) in d.items() looks k up once and compares the value found
    # with v (found == v), as dictitems_contains does, where k and v have the dict's types. A
    # dict that holds promoting ints as its values (dict_int) is read as one, and v may be a
    # promoting int: pair_item_eq compares them, as dict_view_cmp's items do. Keys held as
    # promoting ints (dict_bigkey) have their own lookup. Else the view is made and searched
    # as a list
    d = self.expr(n, "")
    kt = targs(d.t)[0] if is_dict(d.t) else ""
    if view == "keys" and kt != "" and (a.t == kt or (is_opt(a.t) and unopt(a.t) == kt) or (a.t == "bool" and kt == "int") or (a.t == BIG and kt == "int")):
        return self.cmp2(op, a, d)
    pair = kt != "" and (a.t == self.ctype("tuple", targs(d.t)) or (self.dict_int(d.t) and a.t == self.ctype("tuple", [kt, BIG])))
    if view == "keys" or not pair or BIG in kt or held(d.t) != d.t or self.dict_bigkey(d.t):
        # (an Any value is converted to the item type as before, not compared with each item:
        # CPython looks a key up by its hash, and an item only where it is a pair, #2052)
        if view == "keys" and a.t == "dyn" and kt in ["str", "float", "bytes"]:
            dyn_key_hash(self, a, kt)
        return self.cmp2(op, a, self.method(d, view, [], resultsoft=True), a.t != "dyn")
    k = self.tget(a, 0)
    v = self.tget(a, 1)
    e = Val(self.rt("pys_dict_find", "i64", [f"ptr {d.v}", f"i64 {self.to_slot(self.dkey(k, kt))}"], self.key_fx(kt)), "int")
    found = self.label()
    hit = self.label()
    end = self.label()
    result = Ins("phi", "bool", "")
    self.incoming(result, "false", self.cur)
    self.cbr(self.num_cmp(">=", e, Val("0", "int")).v, found, end)
    self.place(found)
    self.pair_item_eq(self.dict_value(d, e.v, True), v, hit)
    self.incoming(result, "false", self.cur)
    self.br(end)
    self.place(hit)
    self.incoming(result, "true", self.cur)
    self.br(end)
    self.place(end)
    value = Val(self.phi(result), "bool")
    return value if op == "in" else Val(self.scalar("xor", [value, Val("true", "bool")]), "bool")


def gen_dict_view_cmp(self, op: str, items: bool, a: Val, b: Val) -> Val:
    # Two keys() (or two items()) views of dicts a and b, compared as CPython's
    # dictview_richcompare compares them, as sets: by their lengths, then whether every key
    # (key and value) of one is in the other. a < b needs fewer, a > b more, and then b's
    # must be in a. As CPython, the one is iterated (a size change raises its RuntimeError)
    # and each key looked up in the other: a key of a class that hashes it is hashed again,
    # a builtin key found by its stored hash (as dict_pair_eq). A value compares as the value
    # found == its own (dictitems_contains). The source value is read before the lookup,
    # whose callbacks may remove it
    src = b if op == ">" or op == ">=" else a
    dst = a if op == ">" or op == ">=" else b
    la = Val(self.mload("int", a.v), "int")
    lb = Val(self.mload("int", b.v), "int")
    used = lb if op == ">" or op == ">=" else la
    sizes = self.num_cmp("==" if op == "!=" else op, la, lb)
    index = self.alloca("int", "")
    self.mstore("int", "0", index)
    count = self.alloca("int", "")
    self.mstore("int", "0", count)
    head = self.label()
    item = self.label()
    step = self.label()
    miss = self.label()
    finish = self.label()
    end = self.label()
    result = Ins("phi", "bool", "")
    self.incoming(result, "false", self.cur)
    self.cbr(sizes.v, head, end)
    self.place(head)
    e = Val(self.rt("pys_dict_next", "i64", [f"ptr {src.v}", f"i64 {self.mload('int', index)}", f"i64 {used.v}", f"i64 {self.mload('int', count)}"]), "int")
    self.cbr(self.num_cmp(">=", e, Val("0", "int")).v, item, finish)
    self.place(item)
    own = self.dict_value(src, e.v, True) if items else Val("", "")
    kt = targs(src.t)[0]
    if kt != "dyn" and self.key_fx(kt) != "":
        key = self.from_slot(self.rt("pys_dict_key", "i64", [f"ptr {src.v}", f"i64 {e.v}"]), kt)
        match = Val(self.rt("pys_dict_find", "i64", [f"ptr {dst.v}", f"i64 {self.to_slot(key)}"], self.key_fx(kt)), "int")
    else:
        match = Val(self.rt("pys_dict_eq_find", "i64", [f"ptr {dst.v}", f"ptr {src.v}", f"i64 {e.v}"], self.key_fx(kt)), "int")
    if items:
        compare = self.label()
        self.cbr(self.num_cmp(">=", match, Val("0", "int")).v, compare, miss)
        self.place(compare)
        self.pair_item_eq(self.dict_value(dst, match.v, True), own, step)
        self.br(miss)
    else:
        self.cbr(self.num_cmp(">=", match, Val("0", "int")).v, step, miss)
    self.place(step)
    self.mstore("int", self.scalar("add", [e, Val("1", "int")]), index)
    self.mstore("int", self.scalar("add", [Val(self.mload("int", count), "int"), Val("1", "int")]), count)
    self.br(head)
    self.place(miss)
    self.incoming(result, "false", self.cur)
    self.br(end)
    self.place(finish)
    self.incoming(result, "true", self.cur)
    self.br(end)
    self.place(end)
    value = Val(self.phi(result), "bool")
    return value if op != "!=" else Val(self.scalar("xor", [value, Val("true", "bool")]), "bool")


def gen_tuple_order(self, op: str, a: Val, b: Val) -> Val:
    # a < b (or <=, >, >=) of tuples of different lengths, as CPython orders them: by the
    # first items that are not equal (an object, list, dict, set or tuple is equal to itself,
    # as CPython finds by identity first), else by their lengths
    la = len(targs(a.t))
    lb = len(targs(b.t))
    lend = self.label()
    ph = Ins("phi", "bool", "")
    for i in range(min(la, lb)):
        x = self.tget(a, i)
        y = self.tget(b, i)
        ldiff = self.label()
        lnext = self.label()
        u = unopt(x.t)
        if is_tuple(x.t) and is_tuple(y.t) and len(targs(x.t)) != len(targs(y.t)):
            self.br(ldiff)  # (tuples of different lengths, never equal)
        else:
            if (x.t in self.classes or is_list(u) or is_dict(u) or is_set(u) or is_tuple(u)) and self.isref(y.t):
                lcmp = self.label()
                self.cbr(self.ptr_cmp('==', x, y).v, lnext, lcmp)
                self.place(lcmp)
            self.cbr(self.cmp2("==", x, y).v, lnext, ldiff)
        self.place(ldiff)
        # (items without the ordering, dicts or objects without __lt__ & co, raise CPython's
        # TypeError only where they are reached, as the runtime's comparison of tuples of one
        # length raises it: equal ones go on to the lengths)
        if is_dict(x.t) and is_dict(y.t):
            self.raise_("TypeError", self.sconst(f"'{op}' not supported between instances of 'dict' and 'dict'"))
        else:
            lenient = self.lenient
            self.lenient = True  # (see richcmp)
            r = self.cmp2(op, x, y)
            self.lenient = lenient
            self.incoming(ph, r.v, self.cur)
            self.br(lend)
        self.place(lnext)
    shorter = {"<": la < lb, "<=": la <= lb, ">": la > lb, ">=": la >= lb}[op]
    self.incoming(ph, "true" if shorter else "false", self.cur)
    self.br(lend)
    self.place(lend)
    return Val(self.phi(ph), "bool")

def gen_optcmp(self, op: str, a: Val, b: Val) -> Val:
    # a op b for numbers of which one or both may be None: == and != compare None as CPython
    # does (None equals only None), and an ordering raises its TypeError for None
    an = self.isnull(a)
    bn = self.isnull(b)
    anyn = an if bn == "false" else bn if an == "false" else self.scalar('or', [Val(an, 'bool'), Val(bn, 'bool')])
    lnone = self.label()
    lval = self.label()
    lend = self.label()
    self.cbr(anyn, lnone, lval)
    self.place(lnone)
    ph = Ins("phi", "bool", "")
    if op == "==" or op == "!=":
        both = "false" if an == "false" or bn == "false" else self.scalar('and', [Val(an, 'bool'), Val(bn, 'bool')])
        self.incoming(ph, both if op == "==" else self.scalar('xor', [Val(both, 'bool'), Val('true', 'bool')]), self.cur)
        self.br(lend)
    else:
        ms: list[str] = []
        for x in ["NoneType", tname(unopt(a.t))]:
            for y in ["NoneType", tname(unopt(b.t))]:
                ms.append(self.sconst(f"'{op}' not supported between instances of '{x}' and '{y}'"))
        if STRICT[0]:
            # (check --strict: driver.strict_diags; the message of the first operand that may be
            # None, under "?" too, as the raise chooses its message as it runs)
            first = f"'{op}' not supported between instances of 'NoneType' and '{tname(unopt(b.t))}'" if an != "false" else f"'{op}' not supported between instances of '{tname(unopt(a.t))}' and 'NoneType'"
            NONEUSES[stub_key(self.line, "TypeError: " + first)] = True
            NONEUSES[stub_key(self.line, "TypeError: ?" + first)] = True
        mn = self.select(bn, Val(ms[0], "str"), Val(ms[1], "str"))
        mf = self.select(bn, Val(ms[2], "str"), Val(ms[3], "str"))
        self.raise_("TypeError", self.select(an, Val(mn, "str"), Val(mf, "str")))
    self.place(lval)
    r = self.cmp2(op, self.deref(a) if is_opt(a.t) else a, self.deref(b) if is_opt(b.t) else b)
    self.incoming(ph, r.v, self.cur)
    self.br(lend)
    self.place(lend)
    return Val(self.phi(ph), "bool")

def gen_numeric_comparable(self, t: str, u: str) -> bool:
    # Matching builtin container trees may differ at numeric leaves. Keep
    # optional/union widening and user comparison callbacks out of this path.
    if ("rec[" in t or "rec[" in u) and self.ueq_type(t) and self.ueq_type(u):
        return True  # paired descriptors preserve each recursive/native layout
    if (t == BIG or u == BIG) and (self.isnum(t) or t == BIG) and (self.isnum(u) or u == BIG):
        return True  # (a promoting int is a number, also as a tuple's item: bigints.py)
    if t == u:
        return self.ueq_type(t)
    if self.isnum(t) and self.isnum(u):
        return True
    if (is_list(t) and is_list(u)) or (is_dict(t) and is_dict(u)) or (is_tuple(t) and is_tuple(u)):
        a = targs(t)
        b = targs(u)
        return len(a) == len(b) and all([self.numeric_comparable(a[i], b[i]) for i in range(len(a))])
    return False

def gen_comparable(self, t: str, u: str) -> bool:
    # can t == u be true at all? (otherwise CPython just answers False)
    if t == "dyn" or u == "dyn":
        # (an Any value may be any value that a box can hold: dynamic.py)
        o = u if t == "dyn" else t
        return o == "dyn" or self.dyn_boxable(self.rec_type(o)) == ""
    if self.object_union(t) or self.object_union(u):
        # (a union of objects and scalars, which may be None: == compares the member that its tag
        # selects, ucmp, where an object's __eq__ may take a value of any type)
        return True
    sides = [(["None"] if is_opt(x) else []) + (umembers(unopt(x)) if is_union(unopt(x)) else [unopt(x)]) for x in [t, u]]
    if any(COMPLEXC in side for side in sides) and (len(sides[0]) > 1 or len(sides[1]) > 1):
        # (a union holding complex numbers, or a complex number and a union: complex_ueq compares
        # them member by member, which no runtime union descriptor does; equal where any two
        # members may be, as the rules below find them: numbers across types, an int-like enum
        # member, a list[int] and a list[float], an object's __eq__, None and a complex | None)
        return any(self.comparable(m1, m2) for m1 in sides[0] for m2 in sides[1])
    if is_union(unopt(t)) or is_union(unopt(u)):
        return self.ueq_type(self.union_type([t, u]))
    if t == u or ((self.isnum(unopt(t)) or unopt(t) == BIG) and (self.isnum(unopt(u)) or unopt(u) == BIG)) or self.wider(t, u) != "" or self.numeric_comparable(t, u):
        return True  # (a promoting int is a number, also where it may be None: bigints.py)
    if COMPLEXC in [t, u] and all(x in [COMPLEXC, "int", "float", "bool", BIG] or is_sopt(x) or self.enum_intlike(x) for x in [t, u]):
        return True  # (a complex number with a zero imaginary part equals its real part, also an int-like enum member's: complex_cmp)
    if COMPLEXC in [t, u] and any(x in self.classes and x != COMPLEXC and self.classes[x].tag != 0 for x in [t, u]):
        return True  # (an object of a class with subclasses, one of which may take a complex number: inherit_cmp)
    return (t == "None" and (u in self.classes or is_opt(u))) or (u == "None" and (t in self.classes or is_opt(t)))

def gen_foreign_eq(self, a: Val, b: Val) -> Val:
    # a == b of types whose values comparable() finds never equal: the __eq__ of a's class
    # where it takes a b, else, where a's class has none or a dataclass's (a builtin type's
    # declines, as object's and a dataclass's do for an object of another class), the __eq__
    # of b's class where it takes an a (CPython's reflected call); Val("", "") where neither
    # applies, and CPython finds them not equal
    if a.t in self.classes and "__eq__" in self.classes[a.t].methods and not (a.t == COMPLEXC and b.t != COMPLEXC):
        # (lib's complex compares complex numbers: CPython's __eq__ declines a value of another
        # type, returning NotImplemented, so that b's reflected method answers)
        if self.cmp_method(a.t, "__eq__", b.t) != "":
            return self.eqcall(self.classes[a.t].methods["__eq__"], True, a, b)
        if not self.classes[a.t].methods["__eq__"].synthetic:
            return Val("", "")
    if self.cmp_method(b.t, "__eq__", a.t) != "":
        return self.eqcall(self.classes[b.t].methods["__eq__"], True, b, a)
    return Val("", "")

# ---- calls
