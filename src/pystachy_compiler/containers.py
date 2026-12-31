"""Containers component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.builtin_bases import BITER, BREPR, BSHOW, bfamily, bfamily_held, bread, bset, bshown
from src.pystachy_compiler.analysis import none_display, walrus_names
from src.pystachy_compiler.bigints import big_tree, held, narrow_type
from src.pystachy_compiler.conversions import ends_in_id
from src.pystachy_compiler.diagnostics import dynamic_program, int_lists, shown
from src.pystachy_compiler.dynamic import dyn_key_hash
from src.pystachy_compiler.frames import IterArg, SetArg
from src.pystachy_compiler.ir import Ins, Val, tmpname
from src.pystachy_compiler.symbols import ClassInfo
from src.pystachy_compiler.names import own_name, short
from src.pystachy_compiler.specs import BIG, BIGOPT, COMPLEXC, EMPTYFS, ITERS, NONE_ITEM, NONEVAR, OBJECTC, OPTTYPES, TYPEMODS, VTUPLE_ITEMS
from src.pystachy_compiler.syntax import Node, made_var, mentions, mk
from src.pystachy_compiler.utils import (
    is_clsval,
    ListLayout,
    atomic_list,
    bool_for_int,
    elem,
    folds,
    has_method,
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
    is_union,
    is_vtuple,
    key_problem,
    none_key,
    list_identity_kind,
    literal,
    lookable,
    rt_bind,
    rt_subst,
    selem,
    set_base,
    targs,
    tname,
    typestr,
    umembers,
    unopt,
)


def gen_list_id_kind(self, t: str) -> int:
    # A program graph opting into dynamic values preserves typed numeric item objects.
    # The payload keeps its existing scalar or nullable layout; identity lives in scanned storage.
    # A function whose numeric proof holds (numeric_only) observes none: its lists are closed or
    # only read as numbers (analysis.numeric_lists), so it reads and stores plain slots
    if self.rtmode or not self.idhere() or self.fn.build.numeric_only:
        return 0
    return list_identity_kind(t)


def gen_list_identity(self, v: Val) -> Val:
    k = self.list_id_kind(v.t)
    if k != 0:
        self.rt("pys_list_identity", "void", [f"ptr {v.v}", f"i64 {k}"])
    return v


def gen_list_item(self, o: Val, i: Val, keep: bool = False) -> Val:
    # Container comparisons retain the stored layout even in a fixed-width caller (keep).
    k = self.list_id_kind(o.t)
    if k != 0:
        b = self.list_get("list.get_identity", [o, i, Val(str(k), "int")])
        if is_opt(elem(o.t)):
            # The typed optional's existing representation box is already valid.
            # Reading its identity must not allocate another representation box.
            value = self.list_value(o, i.v, self.list_get("list.get", [o, i]), keep)
            value.idfrom = b
            return value
        t = BIG if keep and elem(o.t) == "int" and int_lists() else self.item_type(o.t)
        return self.dyn_unbox(Val(b, "dyn"), t)
    return self.list_value(o, i.v, self.list_get("list.get", [o, i]), keep)


def gen_list_value(self, o: Val, i: str, raw: str, keep: bool = False) -> Val:
    # raw, the slot of list o at index i (as pys_list_get takes it), as the item it holds: where the
    # program's lists of ints may hold promoting ints past 64 bits, an int through big_list_value
    if elem(o.t) == "int" and int_lists():
        return self.big_list_value(o, i, raw, keep)
    return self.held_value(self.from_slot(raw, elem(o.t)), keep)  # (a tuple of ints: held, bigints.py)


def gen_list_store(self, o: Val, v: Val, method: str, index: str = "") -> None:
    # v has already been coerced to the list's item type (list_coerce: a promoting int stays one
    # where the list may hold it, big_list_store). Its source box must survive
    # the store: equal payloads can name different objects, including distinct NaNs.
    v = bfamily_held(self, v, elem(o.t))
    k = self.list_id_kind(o.t)
    if v.t == BIG and elem(o.t) == "int" and int_lists() and k == 0:
        self.big_list_store(o, v, method, index)
        return
    layout = ListLayout(o.t, int_lists())
    args = [o]
    if index != "":
        args.append(Val(index, "int"))
    raw = self.select(self.big_fits([v]), self.big_lo(v), Val("-9223372036854775808", "int")) if v.t == BIG else self.to_slot(v)
    args.append(Val(raw, layout.slot))
    if k != 0:
        args.extend([self.dyn_id_box(v), Val(str(k), "int")])
    self.list_write("list." + method + ("_identity" if k != 0 else ""), args)


def gen_list_minmax(self, o: Val, desc: str, maximum: bool) -> Val:
    args = [f"ptr {o.v}", f"ptr {desc}", f"i64 {1 if maximum else 0}"]
    k = self.list_id_kind(o.t)
    if k != 0:
        args.append(f"i64 {k}")
        b = self.rt("pys_list_minmax_identity", "ptr", args)
        return self.dyn_unbox(Val(b, "dyn"), self.item_type(o.t))
    if elem(o.t) == "int" and int_lists():
        return self.big_list_minmax(o, maximum)
    return self.held_value(self.from_slot(self.rt("pys_list_minmax", "i64", args), elem(o.t)))


def gen_list_find(self, o: Val, v: Val, method: str, start: str = "", stop: str = "") -> Val:
    # Queries keep their actual numeric type; coercing a float query to an integer
    # would lose both out-of-range behavior and its object's identity.
    args = [f"ptr {o.v}", "i64 " + self.to_slot(v), f"ptr {self.dyn_id_box(v).v}",
            f"ptr {self.sconst(self.desc(elem(o.t), '=='))}", f"ptr {self.sconst(self.desc(v.t, '=='))}",
            f"i64 {self.list_id_kind(o.t)}"]
    if method == "index":
        args.extend(["i64 " + start, "i64 " + stop])
    symbols = {"find": "pys_list_find_identity", "index": "pys_list_index_identity", "count": "pys_list_count_identity", "remove": "pys_list_remove_identity"}
    r = self.rt(symbols[method], "void" if method == "remove" else "i64", args)
    return Val("null", "None") if method == "remove" else Val(r, "int")


def object_read(self, n: Node) -> bool:
    # Is n a read of an object value whose type is known without compiling it: a variable or a
    # field of one declared object, or an item of a list or a value of a dict of objects there.
    # (Compiling another expression to learn its type might report what the general path's typing
    # of it does not, or instantiate a template for another return type: a call takes that path)
    if n.kind == "name" or n.kind == "attr":
        return self.probe_type(n) == "dyn"
    if n.kind == "index" and len(n.kids) == 2 and (n.kids[0].kind == "name" or n.kids[0].kind == "attr"):
        t = self.probe_type(n.kids[0])
        return (is_list(t) and elem(t) == "dyn") or (is_dict(t) and targs(t)[1] == "dyn")
    return False


SEARCH_SCALARS = ["int", "float", "bool", "str", "None"]


def search_scalar(t: str) -> bool:
    # is t an int, a float, a bool, a str, None, or a union of these: an item type whose values
    # titem_eq compares with an Any value as CPython compares them (list_object_searchable)
    ms = (["None"] if is_opt(t) else []) + (umembers(unopt(t)) if is_union(unopt(t)) else [unopt(t)])
    return all(m in SEARCH_SCALARS for m in ms)


def search_flat(t: str) -> bool:
    # is t a search_scalar type, or a fixed tuple of them (list_object_searchable)
    if is_tuple(t):
        return len(targs(t)) > 0 and all(search_scalar(x) for x in targs(t))
    return search_scalar(t)


def search_members(t: str) -> list[str]:
    # the types an item of type t may hold: its union's members, and None where it may be None
    return (["None"] if is_opt(t) else []) + (umembers(unopt(t)) if is_union(unopt(t)) else [unopt(t)])


def nested_searchable(self, t: str) -> bool:
    # is t a list of search_flat items, or of a union of these (list[int]), that can become an Any
    # value as it is (comparable): list.__eq__ compares it with an Any value item by item, and
    # declines any other value, whose own __eq__ then answers, as titem_eq compares them
    # (list_object_searchable). A list of lists, whose items are typed, cannot become one
    return is_list(t) and elem(t) != "dyn" and all(search_flat(m) for m in search_members(elem(t))) and self.comparable(t, "dyn")


def gen_list_object_searchable(self, t: str) -> bool:
    # may a search of list type t compare its items with an Any value in turn (list_scan): items of
    # a search_scalar type, fixed tuples of them, lists of these (nested_searchable), or a union of
    # these (int | tuple[int, int]), in a list that does not track identity (an int past 64 bits
    # in a list of promoting ints is read as one: list_item). The value is converted to any other
    # item type (bytes, a set, a dict, a class's object), as before: an Any value does not yet
    # compare with each of those as CPython does, and a search would miss an item that CPython
    # finds equal (#2052)
    if not is_list(t) or elem(t) == "dyn" or self.list_id_kind(t) != 0:
        return False
    return all(search_flat(m) or nested_searchable(self, m) for m in search_members(elem(t)))


def gen_list_object_method(self, o: Val, m: str, args: list[Node]) -> Val:
    # o.index(x, start, stop), o.count(x) and o.remove(x) of a list o whose items are not Any
    # values, for x an Any value (an object's storage): its items compared with x in turn
    # (list_scan). The arguments are evaluated in order, then the bounds converted (an Any value
    # or an object with __index__ by its index, method_index), and start and stop clamped to the
    # list's length then, as CPython's list_index_impl clamps them. Val("", "") for any other call,
    # decided before an argument is evaluated: the general path compiles (or reports) it
    if m not in ["index", "count", "remove"] or not self.list_object_searchable(o.t):
        return Val("", "")
    if len(args) == 0 or len(args) > (3 if m == "index" else 1) or any(a.kind in ["kw", "starred", "dstar"] for a in args):
        return Val("", "")
    if not object_read(self, args[0]):
        return Val("", "")
    x = self.expr(args[0], "")
    if x.t != "dyn":
        x = self.dyn_box(x)
    return self.list_object_search(o, x, m, args[1:])


def gen_list_object_search(self, o: Val, x: Val, m: str, rest: list[Node]) -> Val:
    # list_object_method's search for x, an Any value already evaluated: also the general path's,
    # where a call's result is one (builtins.py), with rest the bounds to evaluate after it. A stored
    # dict view has none of these methods, so the lookup need not guard against one.
    bounds: list[Val] = []
    asked: list[int] = []
    for j in range(len(rest)):
        b = self.expr(rest[j], "int")
        if b.t == "dyn" or b.t in self.classes:
            asked.append(len(bounds))
            bounds.append(b)
        else:
            bounds.append(self.coerce(self.as_int(b), "int", f"argument {j + 2} of list.index()"))
    for j in asked:
        bounds[j] = self.method_index(bounds[j], "", "TypeError: slice indices must be integers or have an __index__ method")
    span = [Val("0", "int"), Val("9223372036854775807", "int")]
    if len(bounds) > 0:
        size = Val(self.list_len(o), "int")
        for j in range(len(bounds)):
            b = bounds[j]
            adjusted = Val(self.scalar('add', [b, size]), "int")
            b = Val(self.select(self.num_cmp('<', b, Val('0', "int")).v, adjusted, b), "int")
            span[j] = Val(self.select(self.num_cmp('<', b, Val('0', "int")).v, Val('0', "int"), b), "int")
    return self.list_scan(o, x, span, m)


def gen_search_check(self, o: Val, x: Val) -> None:
    # When o could be a stored dict view, membership may compare x with each item only where x
    # is None, a bool, an int, a float, a str or a tuple of these whose hash agrees with ==. A dict's keys() or items()
    # kept in a variable is a list, where CPython hashes x. Another value (a class's object, a list,
    # a tuple holding one) raises the TypeError its conversion to the item type raised (#2052). Of
    # at most 64 boxes, or the item type's count where a tuple has more: any value that converted
    # to the item type, whose shape it has, is still compared with each item
    e = elem(o.t)
    if any(is_list(m) for m in search_members(e)):
        return  # (no dict's keys() or items() view holds a list, which has no hash: any x is compared)
    most = max([64] + [1 + len(targs(m)) for m in search_members(e) if is_tuple(m)])
    self.rt("pys_dyn_search_check", "void", [f"ptr {x.v}", f"ptr {self.sconst(typestr(e))}", f"i64 {most}"])


def gen_list_scan(self, o: Val, x: Val, span: list[Val], m: str) -> Val:
    # x in o ("in"), o.index(x, start, stop), o.count(x) and o.remove(x) of a list o whose items
    # are not Any values, for x an Any value (an object's storage), as CPython's list_contains,
    # list_index_impl, list_count and list_remove: each item in turn from span[0], while below
    # span[1] (start and stop, clamped where the method begins) and the list's length, read again
    # after each comparison, which may run an __eq__ that changes the list; compared as titem_eq
    # compares a tuple's item (item is x, or item == x). x is not converted to the item type:
    # it may hold a value of another type, which may still equal an item (#2052)
    index = self.alloca("int", "")
    count = self.alloca("int", "")
    self.mstore('int', span[0].v, index)
    self.mstore('int', '0', count)
    cond = self.label()
    inside = self.label()
    body = self.label()
    hit = self.label()
    step = self.label()
    done = self.label()
    end = self.label()
    self.br(cond)
    self.place(cond)
    vi = self.mload('int', index)
    self.cbr(self.num_cmp('<', Val(vi, "int"), span[1]).v, inside, done)
    self.place(inside)
    self.cbr(self.num_cmp('<', Val(vi, "int"), Val(self.list_len(o), "int")).v, body, done)
    self.place(body)
    item = self.list_item(o, Val(vi, "int"))
    matched = self.titem_eq(item, x, hit, None, "")
    self.br(step)
    if matched:
        self.place(hit)
        self.mstore('int', self.scalar('add', [Val(self.mload('int', count), 'int'), Val('1', 'int')]), count)
        self.br(step if m == "count" else end)
    self.place(step)
    self.mstore('int', self.scalar('add', [Val(vi, 'int'), Val('1', 'int')]), index)
    self.br(cond)
    self.place(done)
    if m == "index":
        # (CPython's "%R is not in list": x's repr, which may run its class's __repr__)
        msg = self.rt("pys_str_add", "ptr", [f"ptr {self.dyn_repr(x).v}", f"ptr {self.sconst(' is not in list')}"])
        self.raise_("ValueError", msg)
    elif m == "remove":
        self.raise_("ValueError", self.sconst("list.remove(x): x not in list"))
    else:
        self.br(end)
    self.place(end)
    i = Val(self.mload('int', index), "int")
    if m == "in":
        return self.num_cmp('!=', Val(self.mload('int', count), "int"), Val("0", "int"))  # (1 where an item matched)
    if m == "remove":
        # (an __eq__ that shrank the list past the item deletes nothing, as CPython's list_ass_slice)
        rm = self.label()
        out = self.label()
        self.cbr(self.num_cmp('<', i, Val(self.list_len(o), "int")).v, rm, out)
        self.place(rm)
        self.rt("pys_list_del", "void", [f"ptr {o.v}", f"i64 {i.v}"])
        self.br(out)
        self.place(out)
        return Val("null", "None")
    return i if m == "index" else Val(self.mload('int', count), "int")


def repr_name(c: str) -> str:
    # the name object.__repr__ shows for an object of class c: <__main__.Name object at 0x...>,
    # <module.Name object at 0x...>, of the module CPython's type names (<ast.Constant ...>), and
    # <list_iterator object at 0x...> of a builtin type's, whose module is builtins
    if c.startswith(ITERS + "$") or c == OBJECTC:
        return short(c)
    q = shown(c) if "$" in c and not c.startswith("__main__$") else "__main__." + short(c)
    m = q[: q.rfind(".")]
    return TYPEMODS[m] + q[q.rfind(".") :] if m in TYPEMODS else q


def gen_none_container(self, e: Node) -> Val:
    # a display of None items (none_display) assigned to a variable without a type: a list (a
    # dict of the keys' type) of NONE_ITEM, T | None for the T its first fill gives it, as an
    # empty one's gives it its type (see refine); its slots hold null pointers, None of any T | None
    if e.kind == "binop":
        left = none_display(e.kids[0]) == "list"  # (the operand that is the list: [None] * n, n * [None], [None] * 2 * 3)
        first = self.none_container(e.kids[0]) if left else self.expr(e.kids[0], "")
        second = self.expr(e.kids[1], "") if left else self.none_container(e.kids[1])
        xs = first if left else second
        n = self.as_int(second if left else first)
        if n.t != "int":
            self.err(f"can't multiply sequence by non-int of type '{tname(n.t)}'")
        return Val(self.rt("pys_list_mul", "ptr", [f"ptr {xs.v}", f"i64 {n.v}"]), xs.t)
    if e.kind == "list":
        t = self.ctype("list", [NONE_ITEM])
        r = self.rt("pys_list_new", "ptr", [f"i64 {len(e.kids)}"], t=t)
        for _ in e.kids:
            self.list_write("list.append", [Val(r, t), Val("0", "*" + NONE_ITEM)])
        return Val(r, t)
    ks: list[Val] = []
    kt = ""
    for i in range(0, len(e.kids), 2):
        k = self.expr(e.kids[i], kt)
        if kt != "" and k.t != kt and not self.widens(k.t, kt):
            self.err(f"expected {typestr(kt)} keys, got {typestr(k.t)}; this dict of None values needs an annotation (d: dict[K, V | None] = ...)")
        kt = k.t if kt == "" else kt
        ks.append(k)
    if self.key_problem(kt) != "":
        self.err(self.key_problem(kt))
    r = self.rt("pys_dict_new", "ptr", [f"i64 {self.key_kind(kt, True)}", f"i64 {len(ks)}"], t=self.ctype("dict", [kt, NONE_ITEM]))
    for k in ks:
        self.rt("pys_dict_set", "void", [f"ptr {r}", "i64 " + self.to_slot(self.store_key(k, kt)), "i64 0"], self.key_fx(kt))
    return Val(r, self.ctype("dict", [kt, NONE_ITEM]))

def gen_set_display(self, n: Node, want: str, folded: bool, returnctx: bool = False, resultsoft: bool = False) -> Val:
    # {a, b, ...}: the items, evaluated in order, inserted into a new set (BUILD_SET). One of
    # more than two constants is CPython's frozenset constant of them merged into a new set
    # (SET_UPDATE), which can leave it a smaller table; folded: the iterable of a for loop or
    # a comprehension, of constants, which CPython's AST optimizer makes that frozenset. The
    # constant is the frozenset of the items inserted in order, made again of its elements
    # in the order it has them (the compiler's merge_consts_recursive does that). One of literals
    # is made where the display first runs and kept in a global, which the collector scans: each
    # run after that copies it into a new set, or (folded) is it, as CPython's code object keeps
    # it (an operator's result is made on each run, as CPython leaves one beyond its limits)
    const = (folded or (len(n.kids) > 2 and folds(mk("tuple", "", n.line, n.kids)))) and literal(mk("tuple", "", n.line, n.kids)) and not self.rtmode
    gi = len(self.globs)
    g = f"@fs.{gi}"
    old = ""
    l0 = ""
    ldone = ""
    load = Ins("mach.load", "%ptr", "")  # (of the constant, whose type its items give: below)
    if const:
        self.global_var(g, "frozenset[?]")
        load.a = [Val(g, "%ptr")]
        self.put(load, 1)
        old = tmpname(load.r[0])
        l0 = self.cur
        lmake = self.label()
        ldone = self.label()
        self.cbr(self.scalar_cmp('eq', Val(old, '%ptr'), Val('null', '%ptr')), lmake, ldone)
        self.place(lmake)
    et = selem(want) if is_set(want) and "?" not in want else ""
    given = et != ""
    items: list[Val] = []
    jt = ""
    for e in n.kids:
        if e.kind == "starred":
            self.err("unpacking in a set display ({*xs}) is not supported: use set(xs) or s.update(xs)")
        v = self.expr(e, et, returnctx, resultsoft)
        if et == "dyn" and v.idslot != "":
            # BUILD_SET inserts after evaluating every item; a later walrus must
            # not split repeated reads of one numeric object into separate boxes.
            v.idfrom = self.dyn_id_box(v).v
        if et == "" and v.t != "None":
            et = v.t
        jt = v.t if jt == "" else self.join(jt, v.t) or "-"  # (the items' types together)
        items.append(v)
    if returnctx and given and len([v for v in items if not self.widens(v.t, et) and not self.boxes(v.t, et)]) > 0:
        given = False
        et = ""
        for v in items:
            if et == "" and v.t != "None":
                et = v.t
    if not given and is_tuple(jt):
        et = self.none_items(jt)  # (None among the strs of a tuple's item: str | None)
    elif not given and none_key(jt) and len([v for v in items if v.t == "None" or is_opt(v.t)]) > 0:
        et = jt  # (None among the elements, {None, "a"}: T | None; {None}: a set whose elements are None, set[None])
    if not given and self.class_join(et, jt, "") != "":
        et = jt  # (objects of classes of one hierarchy: of their nearest common base)
    if not given and is_clsval(jt):
        et = jt  # (class objects: of a base class their classes have in common)
    if not given and len(items) > 0 and all(self.refl_builtin_class(v.t) != "" or is_clsval(v.t) for v in items) and len([v for v in items if self.refl_builtin_class(v.t) != ""]) > 0:
        et = "type[object]"  # (builtin classes named, beside class objects or not: their class objects)
    if self.elem_problem(et) != "":
        self.err(self.elem_problem(et))
    if const:
        self.globs[gi].t = self.ctype("frozenset", [et])
        load.t = self.globs[gi].t
    items = [self.set_coerce(v, et) for v in items]
    r = self.rt("pys_set_new", "ptr", [f"i64 {self.key_kind(et)}"], t=self.ctype("set", [et]))
    for v in items:
        self.set_store(r, v, et)
    if folded or (len(items) > 2 and folds(mk("tuple", "", n.line, n.kids))):
        c = self.rt("pys_set_new", "ptr", [f"i64 {self.key_kind(et)}"], t=self.ctype("set", [et]))
        self.rt("pys_set_update_list", "void", [f"ptr {c}", f"ptr {self.rt('pys_set_list', 'ptr', [f'ptr {r}'])}"], self.key_fx(et))
        r = c
        if const:
            self.mstore('%ptr', r, g)
            l1 = self.cur
            self.br(ldone)
            self.place(ldone)
            ph = Ins("phi", self.ctype("frozenset", [et]), "")
            self.incoming(ph, old, l0)
            self.incoming(ph, r, l1)
            r = self.phi(ph)
        if not folded:
            m = self.rt("pys_set_new", "ptr", [f"i64 {self.key_kind(et)}"], t=self.ctype("set", [et]))
            self.rt("pys_set_update", "void", [f"ptr {m}", f"ptr {r}"], self.key_fx(et))
            r = m
    return Val(r, self.ctype("frozenset" if folded else "set", [et]))

def gen_star_items(self, x: Node) -> Val:
    # *x in a list or tuple display, taken where it stands, as CPython's LIST_EXTEND takes it: a
    # tuple's (or NamedTuple's) items as they are, any other iterable's as a new list (a list's
    # copied, a str's characters, a dict's keys, what __iter__ steps through, what range(), map()
    # or a generator expression gives)
    if self.iterator_call(x) or self.is_mapcall(x) or (x.kind == "listcomp" and x.s == "gen"):
        return self.consume(x, "")
    none = "TypeError: Value after * must be an iterable, not NoneType"
    v = self.unwrap(self.bdecay(self.expr(x, ""), BITER), none)  # (builtin_bases.py)
    if v.t in self.nts:
        self.notnone(v, none)
        v = self.ntup(v, True)
    if is_tuple(v.t):
        return v
    if v.t in self.classes and "__len__" in self.classes[v.t].methods and "__iter__" in self.classes[v.t].methods:
        # (with the length hint that CPython's LIST_EXTEND asks of its __len__ after __iter__,
        # ignoring its TypeError, as list() takes them: builtins.as_list)
        self.notnone(v, none)
        r = self.as_list(v, "tuple")
        return Val(self.rt("pys_list_copy", "ptr", [f"ptr {r.v}"], t=r.t), r.t)  # (a new list: __iter__ may return its own's iterator)
    if v.t in self.classes:
        o = v
        v = self.obj_iterator(v, none, f"Value after * must be an iterable, not {tname(v.t)}")
        # (LIST_EXTEND asks for a length hint after __iter__ and before the first item, as list()
        # does: obj_iter's items, taken once it is asked)
        self.obj_len_hint(o, "a display's *")
        if not is_list(v.t) and not is_gen(v.t):
            v = self.drain(v)
        if is_gen(v.t):
            return self.gen_list(v, "")  # (an __iter__ that yields, as bytearray's, or returns a generator: its items, taken here)
    elif v.t == "str":
        return Val(self.rt("pys_str_list", "ptr", [f"ptr {v.v}"]), "list[str]")
    elif v.t == "bytes":
        return Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")
    elif not is_list(v.t):
        v = self.as_list(v, "unpack")  # (a new list)
        if not is_list(v.t):
            self.err(f"Value after * must be an iterable, not {tname(v.t)}")
        return v
    return Val(self.rt("pys_list_copy", "ptr", [f"ptr {v.v}"]), v.t)

def gen_star_display(self, n: Node, want: str) -> Val:
    # [a, *xs] and (a, *xs): the items in order, each starred one's where it stands (star_items):
    # a tuple's become items of the display, any other's a list the display's list is extended
    # with. A tuple display of items alone is a tuple of them; with a list's, a runtime-length one
    w = unopt(want)
    ew = elem(w) if n.kind == "list" and is_list(w) and "?" not in w else targs(w)[0] if n.kind == "tuple" and is_vtuple(w) else ""
    capture = ew == "dyn"
    if want == "" and self.drying == 0 and self.dyn_policy(n.line):
        # Discover the resulting storage before later items can retire a binding.
        # Reuse the statement's dry-type cache; do not change contextual typing.
        # A walrus may first bind or retype a name here. Dry typing does not make
        # those stores, so only inspect expansions independent of every such name.
        rebound: dict[str, bool] = {}
        walrus_names(n, rebound)
        if len(rebound) == 0 and self.typed_now(n):
            capture = self.dyn_dry(n) in ["list[dyn]", "vtuple[dyn]"]
        else:
            for x in n.kids:
                if x.kind == "starred":
                    e = x.kids[0]
                    # Only a standalone, already typed expansion is evidence here;
                    # iterator calls and generators need their consuming context.
                    if self.iterator_call(e) or self.is_mapcall(e) or (e.kind == "listcomp" and e.s == "gen"):
                        continue
                    if not mentions(e, list(rebound)) and self.typed_now(e) and self.dyn_dry(e) in ["list[dyn]", "vtuple[dyn]"]:
                        capture = True
    parts: list[Val] = []
    lists: list[bool] = []
    for x in n.kids:
        v = self.star_items(x.kids[0]) if x.kind == "starred" else self.expr(x, ew)
        if x.kind != "starred" and (capture or self.list_id_kind(self.ctype("list", [v.t])) != 0) and v.idslot != "":
            v.idfrom = self.dyn_id_box(v).v
        if x.kind == "starred" and is_tuple(v.t):
            for i in range(len(targs(v.t))):
                parts.append(self.tget(v, i))
                lists.append(False)
        else:
            parts.append(v)
            lists.append(x.kind == "starred")
    if n.kind == "tuple" and len([b for b in lists if b]) == 0:
        return self.tuple_(parts)
    if len(parts) == 0:
        return self.expr(mk("list", "", n.line, []), want)  # ([*()]: as [] is)
    et = ew
    for i in range(len(parts)):
        t = elem(parts[i].t) if lists[i] else parts[i].t
        if ew == "" and t != et and bfamily(self, et) != "" and t in umembers(et):
            continue  # (a member of a list/dict subclass's family, which et holds: bfamily_item)
        if ew == "" and t != et:
            j = self.join(et, t) if et != "" else t
            if j == "" or "?" in j:
                both = typestr(et) + " | " + typestr(t)
                self.err(f"items of types {typestr(et)} and {typestr(t)} in one display need an annotation where it goes ({'list[' + both + ']' if n.kind == 'list' else 'tuple[' + both + ', ...]'})")
            et = j
    if et == "" or et == "None":
        self.err("cannot infer the type of this display's items; annotate it")
    if n.kind == "list" and self.ctype("list", [et]) == "list[dyn]":
        et = "dyn"  # (where the items are Any values or containers: ctype)
    for i in range(len(parts)):
        if lists[i] and elem(parts[i].t) != et:
            # (a list of other items, an int's where they are int | str: each converted)
            item = made_var("__pys_item", n.line)
            parts[i] = self.listcomp(mk("listcomp", "", n.line, [item, item, self.vnode(parts[i])]), self.ctype("list", [et]))
    r = self.rt("pys_list_new_atomic" if atomic_list(self.ctype("list", [et])) else "pys_list_new", "ptr", [f"i64 {len([b for b in lists if not b])}"], t=self.ctype("list", [et]))
    for i in range(len(parts)):
        if lists[i]:
            self.rt("pys_list_extend", "void", [f"ptr {r}", f"ptr {parts[i].v}"])
        else:
            self.list_store(Val(r, self.ctype("list", [et])), self.list_hold(parts[i], et), "append")
    if n.kind == "list":
        return Val(r, self.ctype("list", [et]))
    if not self.vtuple_holds(et):
        self.err(VTUPLE_ITEMS)
    return Val(self.rt("pys_vtuple_new", "ptr", [f"ptr {r}"]), self.ctype("vtuple", [et]))

def gen_vtuple_holds(self, t: str) -> bool:
    # can a runtime-length tuple hold items of type t: ints, floats, bools, strs (or None with
    # them), Any values, and objects of one of the program's classes, whose pointers a slot holds
    # and the tuple's scanned allocation retains (runtime.c's pys_vtuple_from), also of a union of
    # such classes (a tagged box, unions.py), whose narrowing union_proof.py proves from the
    # tuple's item type
    u = unopt(t)
    if u in ["int", "float", "bool", "str", "dyn", BIG]:
        return True
    return all(m in self.classes and self.classes[m].exc == "" and m not in self.nts for m in (umembers(u) if is_union(u) else [u]))

def gen_iter_elem(self, t: str) -> str:
    # the type of the items a loop over a value of type t gets, or ""
    if is_list(t):
        return elem(t)
    if is_vtuple(t):
        return targs(t)[0]
    if is_set(t):
        return selem(t)
    if is_dict(t):
        return targs(t)[0]
    if t == "str" or is_kw(t):
        return "str"
    if is_tuple(t) and len(targs(t)) > 0 and all(x == targs(t)[0] for x in targs(t)):
        return targs(t)[0]
    return ""

def gen_siter(self, n: Node, et: str, what: str, resultsoft: bool = False, mode: str = "") -> Val:
    # an iterable that a set takes the elements of (set(it), s.update(it), s.union(it), ...),
    # for elements of type et ("": any): a set or frozenset, a dict (CPython takes its keys
    # with their hashes), or else the list of its items, in the order CPython's iterator
    # gives them (a list's, a tuple's, a str's characters, what a generator yields, ...)
    if (et == "" or none_key(et)) and none_display(n) == "list":
        return self.sitems(self.none_container(n), et, what, mode)  # ([None, None]: a list of None, which is each such element)
    if et == "dyn" and (n.kind == "set" or n.kind == "setcomp"):
        # (frozenset({1, 2}) of Any values: the display's own set holds them, dynamic.py)
        return self.sitems(self.expr(n, "set[dyn]", resultsoft=resultsoft), et, what, mode)
    return self.sitems(self.consume(n, self.ctype("list", [et]) if et != "" and et != "None" else "", resultsoft=resultsoft), et, what, mode)

def gen_set_kind(self, et: str) -> str:
    # what tells the tables of sets of et from those of other elements (runtime.c's Set.kind): 0
    # ints, 1 strs or bytes, else the elements' descriptor (key_kind's, by its text)
    t = "int" if et == BIG else held(narrow_type(et))
    return "0" if t == "int" else "1" if t == "str" or t == "bytes" else self.hash_desc(t)

def gen_set_rekind(self, v: Val, et: str) -> Val:
    # set v as a set of elements of type et, which each of its own is as it is (wider): v itself
    # where its table has the kind of et's, else its elements, with their hashes, in a new set of
    # that kind. A table of strs (kind 1) holds no None and looks none up, where one whose
    # elements may be None (none_key) has a descriptor that says so; hash(None) and a str's are
    # the same in both
    t = self.ctype(set_base(v.t), [et])
    if (et == "dyn") != (selem(v.t) == "dyn"):
        # (an Any element that is None is its box, which the null of a set of None, or of str | None,
        # is not as it is, whatever wider() says of None: a table of boxes would hash the null)
        self.err(f"a {typestr(v.t)} as a set of {typestr(et)} is not supported: a set of None or of optional elements is no set of object or Any values as it is (annotate it with the other set's type)")
    if self.set_kind(selem(v.t)) == self.set_kind(et):
        return Val(v.v, t)
    r = self.rt("pys_set_new", "ptr", [f"i64 {self.key_kind(et)}"], t=self.ctype("set", [et]))
    self.rt("pys_set_update", "void", [f"ptr {r}", f"ptr {v.v}"], self.key_fx(et))
    return Val(r, t)

def gen_set_some(self, v: Val) -> Val:
    # a copy of set v, whose elements may be None, without None: what a set that holds no None
    # can share with it, or lose to it
    r = self.rt("pys_set_copy", "ptr", [f"ptr {v.v}"])
    self.rt("pys_set_discard", "void", [f"ptr {r}", "i64 0"], self.key_fx(selem(v.t)))
    return Val(r, v.t)

def gen_set_pair(self, a: Val, b: Val, w: str) -> list[Val]:
    # sets a and b, whose elements' types differ in what may be None (w: wider's of them), as an
    # operator that makes a new set or compares them takes them: both as sets of w (set_rekind),
    # where one of the types holds None as a value of its own (none_key). Other pairs, of tuples
    # whose items may be None, are as they were: their tables' descriptors take None items
    if selem(a.t) == selem(b.t) or not (none_key(selem(a.t)) or none_key(selem(b.t))):
        return [a, b]
    return [self.set_rekind(a, w), self.set_rekind(b, w)]

def gen_sitems(self, v: Val, et: str, what: str, mode: str = "") -> Val:
    # siter's iterable, from its value v: where the set method takes its items (the iterator
    # CPython makes then runs __iter__, and None raises). A set, or a dict's keys, of another
    # type than et, where one of the types holds None as a value of its own (none_key), is made
    # one the method's lookups take: elements that are et's as they are, in a table of et's kind
    # (set_rekind; a dict's keys as their list). mode "probe": the method only looks its
    # elements up in the set, or discards them from it (intersection, difference): they may
    # also be None where the set's are not, and are then taken without it (set_some). mode
    # "peer": the method compares the two sets (isdisjoint, issubset, issuperset): such a set is
    # taken as a set of both types (wider's), as which the caller then takes its own set
    v = self.unwrap(v, "TypeError: 'NoneType' object is not iterable")
    if bset(self.bkind(v.t)) and not (what.endswith(".isdisjoint()") and "__iter__" in self.classes[v.t].methods):
        # an object of a class deriving from set or frozenset: its table, which CPython's
        # set_update_internal and the set methods read also where the class defines __iter__
        # (but isdisjoint(), which iterates over any set that is not exactly one), as a set's
        # (bread)
        v = self.unwrap(bread(self, v, []), "TypeError: 'NoneType' object is not iterable")
    if v.t == "dyn" and (et == "dyn" or (et == "" and mode == "any")):
        # an Any value for a set of Any values (mode "any": set(x) and frozenset(x) that nothing
        # types, whose elements it decides) stays one: runtime.c's set.*_dyn take a set's or a
        # frozenset's table, or a dict's keys, where its box holds one, as the typed methods take a
        # set or a dict, and any other iterable's items as the list of them
        return v
    if v.t == EMPTYFS and et != "":
        v = self.coerce(v, self.ctype("frozenset", [et]))  # (frozenset() that nothing typed: an empty one of the set's elements)
    if v.t == "str":
        v = Val(self.rt("pys_str_list", "ptr", [f"ptr {v.v}"]), "list[str]")
    elif v.t == "bytes":
        v = Val(self.rt("pys_bytes_list", "ptr", [f"ptr {v.v}"]), "list[int]")
    elif v.t == "tuple[]" and et != "":
        v = Val(self.as_list(v, "set").v, self.ctype("list", [et]))  # (() has no item to type: the elements wanted)
        self.decide_value(v, v.t)  # (its list's type, as list(()) decides it: a set's update_list takes its elements)
    elif not is_set(v.t) and not is_dict(v.t):
        v = self.as_list(v, "set")
    if not is_set(v.t) and not is_dict(v.t) and not is_list(v.t):
        self.err(f"'{tname(v.t)}' object is not iterable")
    if et == "dyn" and is_list(v.t) and elem(v.t) != "dyn" and elem(v.t) != NONE_ITEM and "?" not in v.t and self.dyn_boxable(elem(v.t)) == "":
        # (a typed iterable's items, for a set of Any values: a fresh list of their boxes, which
        # the set takes in their order, as CPython takes the items of an iterable that is no set)
        item = mk("name", "__pys_sitem", self.line, [])
        v = self.listcomp(mk("listcomp", "", self.line, [item, made_var("__pys_sitem", self.line), self.vnode(v)]), "list[dyn]")
    it = self.iter_elem(v.t)
    if it == NONE_ITEM and (et == "" or none_key(et)) and is_list(v.t):
        return v  # (a list of None so far, [None] * n: its items are None, which the elements may be)
    if "?" in v.t:
        self.err(f"cannot infer the type of an empty {tname(v.t)}; add a type annotation")
    if et != "" and it != et and self.wider(it, et) != et:
        if mode == "probe" and is_set(v.t) and none_key(it) and not none_key(et) and et not in self.classes and (it == "None" or (self.wider(it, et) == it and unopt(it) == et)):
            return self.set_some(v)
        if mode == "peer" and is_set(v.t) and (none_key(it) or none_key(et)) and self.wider(it, et) != "":
            return self.set_rekind(v, self.wider(it, et))
        self.err(f"{what} of {typestr(v.t)} for a set of {typestr(et)} is not supported: a set holds elements of one type")
    if et != "" and it != et and (none_key(it) or none_key(et)):
        if is_set(v.t):
            return self.set_rekind(v, et)
        if is_dict(v.t):
            return self.keys_list(v)
    if et == "" and self.elem_problem(it) != "":
        self.err(self.elem_problem(it))
    return v

def gen_emptyfs_pair(self, a: Val, b: Val) -> list[Val]:
    # the operands of an operator or a comparison, one of which is frozenset() that nothing typed
    # (EMPTYFS): beside a set it is an empty frozenset of that set's elements (coerce), and two
    # of them are empty frozensets of one type
    if a.t == EMPTYFS and b.t == EMPTYFS:
        return [Val(a.v, "frozenset[int]"), Val(b.v, "frozenset[int]")]
    if a.t == EMPTYFS and is_set(unopt(b.t)):
        return [self.coerce(a, self.ctype("frozenset", [selem(unopt(b.t))])), b]
    if b.t == EMPTYFS and is_set(unopt(a.t)):
        return [a, self.coerce(b, self.ctype("frozenset", [selem(unopt(a.t))]))]
    return [a, b]

def gen_supdate(self, s: str, v: Val, et: str) -> None:
    # set s, of elements of type et, takes the elements of v, a set, a dict or a list (siter), as
    # CPython's update does
    if is_set(v.t):
        self.rt("pys_set_update", "void", [f"ptr {s}", f"ptr {v.v}"], self.key_fx(et))
    elif is_dict(v.t):
        self.rt("pys_set_update_dict", "void", [f"ptr {s}", f"ptr {v.v}"], self.key_fx(et))
    elif v.t == "dyn":
        self.rt("pys_set_update_dyn", "void", [f"ptr {s}", f"ptr {v.v}"], self.key_fx(et))  # (sitems)
    else:
        self.rt("pys_set_update_list", "void", [f"ptr {s}", f"ptr {v.v}"], self.key_fx(et))

def gen_sdiscard(self, ov: str, v: Val, et: str) -> None:
    # set ov (of elements of type et) discards v, which it holds or not; None is no element (but
    # where the elements are objects, which may be None)
    if v.t == "None" and et not in self.classes and et != "dyn" and not self.key_union(et) and not none_key(et):
        return
    if v.t == BIG and et == "int" and int_lists():
        self.rt("pys_set_big_discard", "void", [ov, f"i64 {self.big_lo(v).v}", f"ptr {self.big_hi(v).v}"])  # (bigints.py)
        return
    if is_opt(v.t) and unopt(v.t) == et:
        l1 = self.label()
        l2 = self.label()
        self.cbr(self.isnull(v), l2, l1)
        self.place(l1)
        self.rt("pys_set_discard", "void", [ov, "i64 " + self.to_slot(self.dkey(self.deref(v), et))], self.key_fx(et))
        self.br(l2)
        self.place(l2)
        return
    self.rt("pys_set_discard", "void", [ov, "i64 " + self.to_slot(self.dkey(v, et))], self.key_fx(et))

def gen_sargs(self, o: Val, m: str, args: list[Node]) -> list[SetArg]:
    # the arguments of set o's method m (update(), union(), ...), evaluated in order before it
    # takes the items of any (stake). With several (or for union() and difference(), which copy
    # o first), a generator expression (or map(), filter(), range(), zip(), enumerate(),
    # reversed()) makes its iterator now, where its outermost iterable is evaluated (and range()
    # checks its step, and __iter__ runs), and runs at its turn (a range's items are never all
    # made at once); any other iterable is evaluated now, and its __iter__ runs at its turn
    et = selem(o.t)
    split = len(args) > 1 or m == "union" or m == "difference"
    out: list[SetArg] = []
    for a in args:
        g = self.mapgen(a) if self.is_mapcall(a) else a
        if len(args) > 1 and self.iterator_call(g):
            item = made_var("__item", g.line)
            g = mk("listcomp", "gen", g.line, [item, item, g])
        if g.kind != "listcomp" or g.s != "gen":
            if none_key(et) and none_display(g) == "list":
                out.append(SetArg(self.none_container(g), g))  # ([None, None]: a list of None, siter's)
                continue
            out.append(SetArg(self.consume(g, self.ctype("list", [et]) if et != "" and et != "None" else ""), g))
            continue
        x = SetArg(Val("", ""), g)
        if split:
            x.arg.split = self.label()
            x.v = self.sgen(o, m, g, x.arg)
            x.back = self.label()
            self.br(x.back)
            self.place(x.arg.split)
        out.append(x)
    return out

def gen_stake(self, o: Val, m: str, x: SetArg) -> Val:
    # the items of argument x of set o's method m (sargs), at its turn: a set, a dict or a list,
    # or none (type "") where a generator added (or discarded) each item as it came
    what = f"{'frozenset' if is_fset(o.t) else 'set'}.{m}()"
    mode = "probe" if m in ["intersection", "intersection_update", "difference", "difference_update"] else ""
    if (x.gen.kind != "listcomp" or x.gen.s != "gen") and (m == "update" or m == "difference_update") and is_gen(unopt(x.v.t)):
        # a generator's items go into (or out of) o as it yields them, as a generator
        # expression's do (sgen): the items before a raise stay (#1841)
        v = self.unwrap(x.v, "TypeError: 'NoneType' object is not iterable")
        it = mk("name", "__item", self.line, [])
        self.listcomp(mk("listcomp", "gen", self.line, [it, made_var("__item", self.line), self.owned_node(v)]), o.t, "", o.v, None, "set" if m == "update" else "discard")
        if m == "difference_update":
            self.rt("pys_set_shrink", "void", [f"ptr {o.v}"])
        return Val("", "")
    if (x.gen.kind != "listcomp" or x.gen.s != "gen") and (m == "update" or m == "difference_update") and unopt(x.v.t) in self.classes and unopt(x.v.t) not in self.nts and not bset(self.bkind(unopt(x.v.t))):
        # (an object's items as it gives them where it can: obj_into)
        v = self.as_list(self.unwrap(x.v, "TypeError: 'NoneType' object is not iterable"), "set", o, "set" if m == "update" else "discard")
        return Val("", "") if v.t == "None" else self.sitems(v, selem(o.t), what, mode)
    if x.gen.kind != "listcomp" or x.gen.s != "gen":
        return self.sitems(x.v, selem(o.t), what, mode)
    if x.arg.split == "":
        v = self.sgen(o, m, x.gen, None)
    else:
        self.br(x.arg.trav)
        self.place(x.back)
        v = x.v
    return v if v.t == "" else self.sitems(v, selem(o.t), what, mode)

def gen_sgen(self, o: Val, m: str, g: Node, arg: IterArg | None) -> Val:
    # generator expression g, an argument of set o's method m: update() adds each item to o as
    # it is yielded, and difference_update() discards it (none: a Val of type ""), as CPython's
    # set_update_internal and set_difference_update_internal do; the others take a list of them
    if m == "update" or m == "difference_update":
        self.listcomp(g, o.t, "", o.v, arg, "set" if m == "update" else "discard")
        return Val("", "")
    et = selem(o.t)
    return self.listcomp(g, self.ctype("list", [et]) if et != "" and et != "None" else "", "", "", arg)

def gen_keys_list(self, v: Val) -> Val:
    # a dict's keys (or v as it is), where CPython iterates over a dict as over any iterable
    return Val(self.rt("pys_dict_keys", "ptr", [f"ptr {v.v}"]), self.ctype("list", [targs(v.t)[0]])) if is_dict(v.t) else v

def gen_set_new(self, name: str, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    # set(), set(it), frozenset(), frozenset(it): a new set (frozenset) of the elements of it,
    # made as CPython's make_new_set makes it (set_update_internal: a set's table is merged, a
    # dict's keys are added after one resize for them all, any other iterable's items are added
    # in order); frozenset(f) of a frozenset is f itself
    fz = name == "frozenset"
    for a in args:
        if a.kind == "kw":
            self.err(f"{name}() takes no keyword arguments")
    if len(args) > 1:
        self.err(f"{name} expected at most 1 argument, got {len(args)}")
    if want == "dyn":
        want = "frozenset[dyn]" if fz else "set[dyn]"  # (a set that flows into dynamic storage holds dynamic values: dynamic.py)
    w = want if is_set(want) and is_fset(want) == fz and "?" not in want else ""
    if is_aset(want) and "?" not in want:
        w = self.ctype(name, [selem(want)])  # (for an AbstractSet[T]: a set[T], or a frozenset[T], which is one)
    if len(args) == 0:
        if w == "" and fz and not is_set(unopt(want)):
            # frozenset() that nothing types: empty for good, so an empty frozenset[T] or
            # AbstractSet[T] of any T where one is expected (coerce); its table is an int's,
            # whose lookups hash any slot
            return Val(self.rt("pys_set_new", "ptr", ["i64 0"]), EMPTYFS)
        if w == "":
            self.err(f"cannot infer the type of an empty {name}; add a type annotation ({'s: set[T] = set()' if not fz else 'f: frozenset[T] = frozenset()'})")
        return Val(self.rt("pys_set_new", "ptr", [f"i64 {self.key_kind(selem(w))}"], t=self.ctype("set", [selem(w)])), w)
    v = self.siter(args[0], selem(w) if w != "" else "", f"{name}()", resultsoft, "any")
    if v.t == "dyn":
        self.dyn_object_only("iteration", [v])
        # (an Any value's elements: a new set of Any values, or of frozenset(x) the frozenset x
        # holds, as CPython's frozenset() gives an exact frozenset itself)
        t = self.ctype(name, ["dyn"])
        if fz:
            return Val(self.rt("pys_set_frozen_dyn", "ptr", [f"ptr {v.v}", f"i64 {self.key_kind('dyn')}"]), t)
        r = self.rt("pys_set_new", "ptr", [f"i64 {self.key_kind('dyn')}"], t=t)
        self.supdate(r, v, "dyn")
        return Val(r, t)
    it = self.iter_elem(v.t)
    t = self.ctype(name, [selem(w) if w != "" else "None" if it == NONE_ITEM else self.none_items(it)])  # (set([None, None]): set[None])
    if fz and is_fset(v.t) and not is_aset(v.t):
        # (frozenset(f) of a frozenset is f; an AbstractSet's value may be a set, and is copied, as
        # is an object of a class deriving from frozenset, which siter gives as a set: bread)
        return Val(v.v, t)
    if is_set(v.t):
        return Val(self.rt("pys_set_copy", "ptr", [f"ptr {v.v}"]), t)
    r = self.rt("pys_set_new", "ptr", [f"i64 {self.key_kind(selem(t))}"], t=self.ctype("set", [selem(t)]))
    self.supdate(r, v, selem(t))
    return Val(r, t)

def gen_setop(self, op: str, a: Val, b: Val) -> Val:
    # a | b, a & b, a - b and a ^ b of sets or frozensets: a new one of a's kind, made as
    # CPython's set_or, set_intersection, set_difference and set_symmetric_difference make it
    w = self.wider(selem(a.t), selem(b.t))
    if w == "":
        self.err(f"unsupported operand types for {op}: {typestr(a.t)} and {typestr(b.t)} (a set holds elements of one type)")
    fn = "pys_set_or" if op == "|" else "pys_set_and" if op == "&" else "pys_set_sub" if op == "-" else "pys_set_xor"
    ab = self.set_pair(a, b, w)  # (a set[str] and a set[str | None]: tables of one kind)
    # (the result is of the left operand's kind of set, which CPython's is: an AbstractSet's too;
    # a union, intersection or symmetric difference may hold b's elements, a difference only a's)
    t = self.ctype(set_base(a.t), [w])
    return Val(self.rt(fn, "ptr", [f"ptr {ab[0].v}", f"ptr {ab[1].v}"], self.key_fx(selem(a.t)) + self.key_fx(selem(b.t)), t if fn != "pys_set_sub" else ""), t)

def gen_smethod(self, o: Val, m: str, args: list[Node]) -> Val:
    # a method of a set or frozenset o, run as CPython's setobject.c runs it; the iterables the
    # methods take are those siter takes, each evaluated before the method runs (its *args)
    fz = is_fset(o.t)
    tn = "frozenset" if fz else "set"
    et = selem(o.t)
    if not has_method(tn, m):
        self.err(f"'{tn}' object has no attribute '{m}'")
    for a in args:
        if a.kind == "kw":
            self.err(f"{tn}.{m}() takes no keyword arguments")
    n = len(args)
    if (m == "pop" or m == "clear" or m == "copy") and n > 0:
        self.err(f"{tn}.{m}() takes no arguments ({n} given)")
    if m in "add discard remove symmetric_difference symmetric_difference_update isdisjoint issubset issuperset".split() and n != 1:
        self.err(f"{tn}.{m}() takes exactly one argument ({n} given)")
    ov = f"ptr {o.v}"
    kx = self.key_fx(et)  # (Ins.x of the ops that hash or compare elements)
    none = Val("null", "None")
    if self.set_int(o.t) and m in ["add", "pop", "discard", "remove"]:
        bm = self.big_set_method(o, m, args)  # (elements past 64 bits: bigints.py)
        if bm.t != "":
            return bm
    if m == "add":
        self.set_store(o.v, self.set_coerce(self.expr(args[0], et), et), et)
        return none
    if m == "discard" or m == "remove":
        v = self.big_opt_narrow(self.expr(args[0], et))  # (an element holds a 64-bit int: bigints.py)
        if et == "int" and v.t == "dyn":
            entry = self.int_key_entry(o, v, m == "remove")
            found = self.label()
            end = self.label()
            self.cbr(self.num_cmp(">=", Val(entry, "int"), Val("0", "int")).v, found, end)
            self.place(found)
            self.rt("pys_set_slot_del", "void", [ov, f"i64 {entry}"])
            self.br(end)
            self.place(end)
            return none
        if (v.t == "None" or (is_opt(v.t) and unopt(v.t) == et)) and et not in self.classes and et != "dyn" and not self.key_union(et) and not none_key(et):
            # None is no element (but an object's): discard() does nothing, remove() raises
            # KeyError: None
            if m == "remove":
                self.guard(self.isnull(v) if v.t != "None" else "true", "KeyError: None")
                if v.t == "None":
                    return none
                v = self.deref(v)
            else:
                self.sdiscard(ov, v, et)
                return none
        k = self.dkey(v, et)
        if m == "remove" and bool_for_int(v.t, et):
            # a bool where the elements are ints removes the int it equals, and CPython's
            # KeyError names it as the bool it is (KeyError: True), where the runtime's would
            # name the int
            l1 = self.label()
            l2 = self.label()
            self.cbr(self.num_cmp('==', Val(self.rt('pys_set_has', 'i64', [ov, 'i64 ' + self.to_slot(k)], kx), "int"), Val('0', "int")).v, l1, l2)
            self.place(l1)
            self.key_error(v)
            self.place(l2)
            m = "discard"
        slot = self.to_slot(k)
        if m == "remove":
            self.bytes_lookup(k, et, "pys_set_has", [ov, "i64 " + slot], kx)  # (a bytes element's KeyError: exceptions.py)
        self.rt("pys_set_discard" if m == "discard" else "pys_set_remove", "void", [ov, "i64 " + slot], kx)
        return none
    if m == "pop":
        return self.held_value(self.from_slot(self.rt("pys_set_pop", "i64", [ov]), et))  # (a tuple of ints: bigints.held)
    if m == "clear":
        self.rt("pys_set_clear", "void", [ov])
        return none
    if m == "copy":
        return o if fz and not is_aset(o.t) else Val(self.rt("pys_set_copy", "ptr", [ov]), o.t)  # (frozenset.copy() is the frozenset; an AbstractSet's value may be a set)
    if m == "update" or m == "union" or m == "intersection" or m == "intersection_update" or m == "difference" or m == "difference_update":
        # CPython evaluates every argument first, in order, then the method takes the items of
        # each in turn (sargs, stake): update() adds a generator's (or map()'s, filter()'s) as
        # it yields them, which may see the set change, and difference_update() discards them so
        sa = self.sargs(o, m, args)
        if m == "update" or m == "difference_update":
            for x in sa:
                v = self.stake(o, m, x)
                if v.t == "":
                    pass  # (a generator: each item went as it came)
                elif m == "update":
                    self.supdate(o.v, v, et)
                elif v.t == "dyn":
                    self.rt("pys_set_isub_dyn", "void", [ov, f"ptr {v.v}"], kx)  # (an Any value: sitems)
                else:
                    self.rt("pys_set_isub" if is_set(v.t) else "pys_set_isub_list", "void", [ov, f"ptr {self.keys_list(v).v}"], kx)
            return none
        if m == "union":
            r = Val(self.rt("pys_set_copy", "ptr", [ov]), o.t)
            for x in sa:
                v = self.stake(o, m, x)
                if is_set(v.t):
                    self.rt("pys_set_union_more", "void", [f"ptr {r.v}", ov, f"ptr {v.v}"], kx)  # (but o itself)
                elif v.t == "dyn":
                    self.rt("pys_set_union_more_dyn", "void", [f"ptr {r.v}", ov, f"ptr {v.v}"], kx)  # (an Any value, but o itself)
                else:
                    self.supdate(r.v, v, et)
            return r
        if m == "intersection" or m == "intersection_update":
            r = o if n > 0 else Val(self.rt("pys_set_copy", "ptr", [ov]), o.t)
            for x in sa:
                v = self.stake(o, m, x)
                if v.t == "dyn":
                    r = Val(self.rt("pys_set_and_dyn", "ptr", [f"ptr {r.v}", f"ptr {v.v}"], kx), o.t)  # (an Any value: sitems)
                    continue
                r = Val(self.rt("pys_set_and" if is_set(v.t) else "pys_set_and_list", "ptr", [f"ptr {r.v}", f"ptr {self.keys_list(v).v}"], kx, o.t if is_set(v.t) else ""), o.t)
            if m == "intersection":
                return r
            self.rt("pys_set_assign", "void", [ov, f"ptr {r.v}"])  # (o takes the intersection's table)
            return none
        if n == 0:
            return Val(self.rt("pys_set_copy", "ptr", [ov]), o.t)
        x = sa[0]
        if (x.gen.kind == "listcomp" and x.gen.s == "gen") or (unopt(x.v.t) in self.classes and not bset(self.bkind(unopt(x.v.t)))):
            # code runs as its items are taken (a generator's, __iter__): CPython's
            # set_copy_and_difference has copied o before
            r = Val(self.rt("pys_set_copy", "ptr", [ov]), o.t)
            self.rt("pys_set_isub_list", "void", [f"ptr {r.v}", f"ptr {self.stake(o, m, x).v}"], kx)
        else:
            v = self.stake(o, m, x)
            r = Val(self.rt("pys_set_sub" if is_set(v.t) else "pys_set_sub_dict" if is_dict(v.t) else "pys_set_sub_dyn" if v.t == "dyn" else "pys_set_sub_list", "ptr", [ov, f"ptr {v.v}"], kx), o.t)
        for x in sa[1:]:
            v = self.stake(o, m, x)
            if v.t == "dyn":
                self.rt("pys_set_isub_dyn", "void", [f"ptr {r.v}", f"ptr {v.v}"], kx)
                continue
            self.rt("pys_set_isub" if is_set(v.t) else "pys_set_isub_list", "void", [f"ptr {r.v}", f"ptr {self.keys_list(v).v}"], kx)
        return r
    if (m == "issuperset" or m == "isdisjoint") and ((args[0].kind == "listcomp" and args[0].s == "gen") or self.is_mapcall(args[0])):
        # CPython takes a generator's items until one decides: one o lacks (issuperset), or one
        # it holds (isdisjoint), and the generator runs no further
        g = self.mapgen(args[0]) if self.is_mapcall(args[0]) else args[0]
        e = mk("cmp", "in" if m == "issuperset" else "not in", g.line, [g.kids[0], self.vnode(o)])
        return self.listcomp(mk("listcomp", "gen", g.line, [e] + g.kids[1:]), "", "all")
    vs = [self.siter(a, et, f"{tn}.{m}()", mode="peer" if m in ["isdisjoint", "issubset", "issuperset"] else "") for a in args]
    v = vs[0]
    if is_set(v.t) and selem(v.t) != et and (none_key(selem(v.t)) or none_key(et)) and m in ["isdisjoint", "issubset", "issuperset"]:
        # (a set whose elements may be None where o's are not, taken as a set of both types
        # (sitems's peer): o is compared as one too)
        ov = f"ptr {self.set_rekind(o, selem(v.t)).v}"
        kx = self.key_fx(selem(v.t))
    if v.t == "dyn":
        # an Any value of a set of Any values (sitems): runtime.c's set.*_dyn choose by its box
        if m == "symmetric_difference":
            return Val(self.rt("pys_set_xor_dyn", "ptr", [ov, f"ptr {v.v}"], kx), o.t)
        if m == "symmetric_difference_update":
            self.rt("pys_set_ixor_dyn", "void", [ov, f"ptr {v.v}"], kx)
            return none
        hit = self.rt("pys_set_isdisjoint_dyn" if m == "isdisjoint" else "pys_set_le_dyn" if m == "issubset" else "pys_set_ge_dyn", "i64", [ov, f"ptr {v.v}"], kx)
        return self.num_cmp('!=', Val(hit, "int"), Val('0', "int"))
    if m == "symmetric_difference":
        return Val(self.rt("pys_set_xor" if is_set(v.t) else "pys_set_xor_dict" if is_dict(v.t) else "pys_set_xor_list", "ptr", [ov, f"ptr {v.v}"], kx, o.t if is_set(v.t) else ""), o.t)
    if m == "symmetric_difference_update":
        self.rt("pys_set_ixor" if is_set(v.t) else "pys_set_ixor_dict" if is_dict(v.t) else "pys_set_ixor_list", "void", [ov, f"ptr {v.v}"], kx)
        return none
    if m == "isdisjoint":
        hit = self.rt("pys_set_isdisjoint" if is_set(v.t) else "pys_set_isdisjoint_list", "i64", [ov, f"ptr {self.keys_list(v).v}"], kx)
    elif is_set(v.t):
        hit = self.rt("pys_set_cmp", "i64", [ov, f"ptr {v.v}", "i64 1" if m == "issubset" else "i64 3"], kx)
    else:
        hit = self.rt("pys_set_le_list" if m == "issubset" else "pys_set_ge_list", "i64", [ov, f"ptr {self.keys_list(v).v}"], kx)
    return self.num_cmp('!=', Val(hit, "int"), Val('0', "int"))

def gen_fromkeys(self, args: list[Node], want: str, resultsoft: bool = False) -> Val:
    # dict.fromkeys(xs, v=None): a dict of xs's items, each mapped to v. Both are evaluated
    # first; a dict's keys go into a table sized for them, any other iterable's one by one
    for a in args:
        if a.kind == "kw":
            self.err("dict.fromkeys() takes no keyword arguments")
    if len(args) == 0 or len(args) > 2:
        self.err(f"fromkeys expected {'at least 1 argument' if len(args) == 0 else 'at most 2 arguments'}, got {len(args)}")
    if want == "dyn":
        want = "dict[dyn,dyn]"  # (a new dict that flows into Any storage holds Any items, as a display does)
    kv = targs(want) if is_dict(want) and "?" not in want else ["", ""]
    w = self.ctype("list", [kv[0]]) if kv[0] != "" and (args[0].kind == "list" or args[0].kind == "listcomp") else ""
    if kv[0] != "" and args[0].kind == "dict" and len(args[0].kids) == 0:
        w = want  # ({} has no key to type: the keys wanted)
    xs = self.consume(args[0], w, resultsoft=resultsoft) if self.iterator_call(args[0]) and args[0].kids[0].s == "range" else self.expr(args[0], w, resultsoft=resultsoft)
    V = kv[1]
    v = self.expr(args[1], V, resultsoft=resultsoft) if len(args) == 2 else Val("null", "None")
    if is_opt(xs.t):
        xs = self.unwrap(xs, "TypeError: 'NoneType' object is not iterable")
    if xs.t == "str":
        xs = Val(self.rt("pys_str_list", "ptr", [f"ptr {xs.v}"]), "list[str]")
    elif xs.t == "bytes":
        xs = Val(self.rt("pys_bytes_list", "ptr", [f"ptr {xs.v}"]), "list[int]")
    elif xs.t == "tuple[]" and kv[0] != "":
        xs = Val(self.as_list(xs, "fromkeys").v, self.ctype("list", [kv[0]]))  # (() has no item to type: the keys wanted)
    elif not is_dict(xs.t):
        xs = self.as_list(xs, "fromkeys")
    if not is_list(xs.t) and not is_dict(xs.t):
        self.err(f"'{tname(xs.t)}' object is not iterable")
    K = targs(xs.t)[0] if is_dict(xs.t) else elem(xs.t)
    if self.key_problem(K) != "":
        self.err(self.key_problem(K))
    if v.t == "None" and V == "":
        self.err(f"dict.fromkeys(keys{', None' if len(args) == 2 else ''}) needs the type of the dict it makes, whose values are None: annotate it (d: dict[K, V | None] = ...)")
    if v.t == "None" and self.optional(V) != V:
        self.err(f"dict.fromkeys(keys{', None' if len(args) == 2 else ''}) needs values that can be None ({OPTTYPES}), not {typestr(V)}: give a value")
    V = v.t if V == "" else V
    t = self.ctype("dict", [K, V])
    v = self.list_hold(v, targs(t)[1]) if held(targs(t)[1]) != targs(t)[1] else self.coerce(v, V)  # (a tuple of ints as the dict holds it: bigints.held)
    v = bfamily_held(self, v, targs(t)[1])  # (V's family, where ctype gives the dict's values it)
    if t == "dict[dyn,dyn]" and (K != "dyn" or V != "dyn"):
        # (a dict of Any containers holds boxes, keys too, ctype: the keys and the value boxed first)
        if is_dict(xs.t):
            xs = self.as_list(xs, "fromkeys")
        if elem(xs.t) != "dyn":
            item = made_var("__item", self.line)
            xs = self.listcomp(mk("listcomp", "", self.line, [mk("name", "__item", self.line, []), item, self.vnode(xs)]), "list[dyn]")
        K = "dyn"
        v = self.coerce(v, "dyn")
    if is_dict(xs.t):
        return Val(self.rt("pys_dict_fromkeys_dict", "ptr", [f"ptr {xs.v}", "i64 " + self.to_slot(v)], self.key_fx(K), t), t)
    return Val(self.rt("pys_dict_fromkeys", "ptr", [f"i64 {self.key_kind(K, True)}", f"ptr {xs.v}", "i64 " + self.to_slot(v)], self.key_fx(K), t), t)

def gen_affix_any(self, tup: Val, m: str, av: list[str], base: str = "str") -> Val:
    # s.startswith((a, b, ...), start, end) (or endswith), as CPython's loop over the tuple: each
    # item in order, stopping at the first that matches (False for an empty tuple); an item that
    # is None raises when it is reached. av: the call's arguments, the item's place left empty
    lend = self.label()
    ph = Ins("phi", "bool", "")
    if is_vtuple(tup.t):
        # (a tuple whose length the run decides: the same loop, over the items it holds)
        size = Val(self.mload("int", tup.v), "int")
        index = self.alloca("int", "")
        self.mstore("int", "0", index)
        cond = self.label()
        body = self.label()
        step = self.label()
        self.br(cond)
        self.place(cond)
        vi = self.mload("int", index)
        self.incoming(ph, "false", self.cur)
        self.cbr(self.num_cmp("<", Val(vi, "int"), size).v, body, lend)
        self.place(body)
        item = self.from_slot(self.rt("pys_vtuple_get", "i64", [f"ptr {tup.v}", f"i64 {vi}"]), targs(tup.t)[0])
        if is_opt(item.t):
            self.guard(self.ptr_cmp('==', item, Val('null', 'None')).v, f"TypeError: tuple for {m} must only contain str, not NoneType" if base == "str" else "TypeError: a bytes-like object is required, not 'NoneType'")
        c = self.rres(self.rt(f"pys_{base}_{m}", "i64", [av[0], f"ptr {item.v}"] + av[2:]), "bool")
        self.incoming(ph, "true", self.cur)
        self.cbr(c.v, lend, step)
        self.place(step)
        self.mstore("int", self.scalar("add", [Val(vi, "int"), Val("1", "int")]), index)
        self.br(cond)
        self.place(lend)
        return Val(self.phi(ph), "bool")
    for i in range(len(targs(tup.t))):
        item = self.tget(tup, i)
        if is_opt(item.t):
            self.guard(self.ptr_cmp('==', item, Val('null', 'None')).v, f"TypeError: tuple for {m} must only contain str, not NoneType" if base == "str" else "TypeError: a bytes-like object is required, not 'NoneType'")
        c = self.rres(self.rt(f"pys_{base}_{m}", "i64", [av[0], f"ptr {item.v}"] + av[2:]), "bool")
        nx = self.label()
        self.incoming(ph, "true", self.cur)
        self.cbr(c.v, lend, nx)
        self.place(nx)
    self.incoming(ph, "false", self.cur)
    self.br(lend)
    self.place(lend)
    return Val(self.phi(ph), "bool")

def gen_optdefault(self, d: Val, t: str) -> str:
    # the type of d.get(k, d) and d.pop(k, d) for values of type t: t | None for a default
    # that may be None
    if (d.t == "None" or (is_opt(d.t) and unopt(d.t) == t)) and t not in self.classes and self.optional(t) != "":
        return self.optional(t)
    return t

def gen_key_kind(self, kt: str, dictionary: bool = False, built: bool = False) -> str:
    # the key kind of a new dict whose keys have type kt (runtime.c's Dict.kind): 0 int, 1 str,
    # or a tuple or object key's type descriptor (hash_desc)
    # Every module in a Dynamic Any program shares the dictionary hash scheme:
    # a later comparison may look up a native key in a differently typed dict.
    # The marker preserves the original slots and records Python's hash/probe
    # scheme from insertion, including deletions; equality never rehashes keys.
    kt = "int" if kt == BIG else held(narrow_type(kt))  # (a promoting int's container holds ints, a tuple of them as a list holds it: bigints.py)
    if dictionary and dynamic_program() and not self.rtmode:
        if kt == "str" or kt == "bytes":
            return "3"  # 1 | KTAG: !s hashes, slots and probes, without a descriptor walk
        d = self.hash_desc(kt)
        d = d if "H" in d or "A" in d else "!" + d
    elif kt == "int" or kt == "str" or kt == "bytes":
        return "0" if kt == "int" else "1"  # (bytes keys are hashed and compared as strs of their bytes)
    else:
        d = self.hash_desc(kt)
    if built and dictionary and (d.startswith("!") or "H" in d or "A" in d):
        # built: what empty.kind stores into a dict result that may already hold a table (a
        # call cycle's forwarded result, filled once the cycle recurses). Keys that CPython's
        # hash places (runtime.c's khash) gave that table KTAG at its first build: the kind
        # keeps it, as clear() keeps it on a dict without a table, where build sets it anyway.
        # The descriptor alone would make its lookups and insertions probe twice its slots.
        return f"ptrtoint (ptr getelementptr (i8, ptr {self.sconst(d)}, i64 2) to i64)"
    return f"ptrtoint (ptr {self.sconst(d)} to i64)"

def gen_key_class(self, t: str) -> bool:
    # can objects of class t be dict keys and set elements: those of the program's classes, but
    # a NamedTuple's (a tuple's hash) and an exception class's
    return t in self.classes and t not in self.nts and self.classes[t].exc == "" and not self.is_iface(t)

def gen_key_items(self, t: str) -> bool:
    # are the items of tuple t a key's: int, bool, str, objects (key_class), str or an object
    # that may be None, class objects of exception classes, and such tuples (utils.key_items,
    # objects too)
    for x in targs(t):
        u = unopt(x)
        if x != "int" and x != "bool" and u != "str" and u != "bytes" and x != "exctype" and not is_clsval(x) and not self.key_class(u) and not (is_tuple(u) and self.key_items(u)):
            return False
    return True

def gen_key_union(self, t: str) -> bool:
    # is t a union of classes whose objects hash and compare by identity alone (no class an object
    # of a member may be of defines __hash__ or __eq__): a key, as an object of one such class is.
    # runtime.c hashes and compares the object its box holds, not the box (#1452)
    return is_union(t) and all([self.key_class(m) and len([c for c in self.hash_classes(m) if self.hash_kind(c.name) != "id"]) == 0 for m in umembers(t)])

def gen_key_problem(self, t: str) -> str:
    # why t cannot be a dict's key type, or "" (utils.key_problem): objects too, and dynamic values
    # (hashed by their types at run time: TypeError: unhashable type)
    t = narrow_type(t)  # (a promoting int, also a tuple's, is a key as a 64-bit int: bigints.py)
    if self.is_iface(unopt(t)):
        return f"dict keys cannot be values of {typestr(unopt(t))}: an interface's objects hash and compare as their classes do, which only the run time knows"
    if t == "dyn" or self.key_class(t) or self.key_union(t) or (is_tuple(t) and self.key_items(t)):
        return ""
    if is_opt(t) and t != NONEVAR and t != NONE_ITEM and is_tuple(unopt(t)) and self.key_items(unopt(t)):
        return ""  # (a tuple key that may be None, objects among its items too)
    if is_union(t) and self.reference_union(t) and all([self.key_class(m) for m in umembers(t)]):
        return key_problem(t) + " (a union's classes must hash and compare by identity: none may define __hash__ or __eq__)"
    if is_fset(t) and self.elem_problem(selem(t)) == "":
        return ""  # (hashed by runtime.c's hfset and compared as sets are, by its descriptor F)
    if t in self.nts:
        return key_problem(t) + " (a NamedTuple, which CPython hashes as the tuple of its fields)"
    if t in self.classes and self.classes[t].exc != "":
        return key_problem(t) + " (an exception object)"
    return key_problem(t)

def gen_elem_problem(self, t: str) -> str:
    # why t cannot be the element type of a set, or "": the types of dict keys (key_problem)
    return self.key_problem(t).replace("dict keys", "set elements")

def gen_hash_kind(self, c: str) -> str:
    # how CPython hashes an object of class c (not of a subclass): "id" by identity, as object's
    # __hash__ does, "user" by c's __hash__, or "" not at all: a class that defines __eq__ but not
    # __hash__ has __hash__ = None (TypeError: unhashable type), which its subclasses inherit
    ms = self.classes[c].methods
    if "__hash__" in ms and ("__eq__" not in ms or self.derives(ms["__hash__"].cls, ms["__eq__"].cls)):
        return "user"
    # (nor a class that derives from a builtin container, whose __eq__ and __hash__ = None it has)
    return "" if "__eq__" in ms or self.bkind(c) != "" else "id"

def gen_hash_classes(self, t: str) -> list[ClassInfo]:
    # the classes an object of static class t may be of (its own, and those derived from it),
    # which hash_kind tells apart by their methods: an attribute that is no method (__hash__ =
    # None, which CPython's unhashable classes have) is an error
    cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, t)] if self.classes[t].tag > 0 else [self.classes[t]]
    for c in cs:
        for m in ["__hash__", "__eq__"]:
            if m in c.ftypes and m not in c.methods:
                self.err(f"class attribute {m} of {shown(c.name)} is not supported where its objects are hashed: define a method, or leave __hash__ out")
    return cs

def gen_hash_desc(self, t: str) -> str:
    # runtime.c's descriptor of keys of type t (Dict.kind): desc's, but an object is P<id> where
    # it hashes and compares by identity alone (no class it may be of defines __eq__ or
    # __hash__), else H<id>, which hashes through the program (obj_hash) and compares as O<id>
    if self.key_union(t):
        # U<n>: each member's tag and P<id>, as a union's descriptor lists them (gen_plain_desc)
        ms = umembers(t)
        out = "U" + str(len(ms)) + ":"
        for i in range(len(ms)):
            md = self.hash_desc(ms[i])
            out += str(self.utag(ms[i])) + ":" + md + ("." if i + 1 < len(ms) and ends_in_id(md) else "")
        return out
    if t in self.classes:
        d = self.desc(t, "==")
        for c in self.hash_classes(t):
            f = c.methods["__hash__"] if self.hash_kind(c.name) == "user" else None
            if f is not None and f.bad != "":
                self.err(f.bad)
        p = len([c for c in self.hash_classes(t) if self.hash_kind(c.name) != "id"]) == 0
        if not p and t not in self.hcls:
            self.hcls[t] = True
        return ("P" if p else "H") + d[1:]
    if is_opt(t) and t != NONEVAR:
        return "?" + self.hash_desc(unopt(t))
    if is_tuple(t) and len(targs(t)) <= 9:
        return "T" + str(len(targs(t))) + "".join(["J" if x == BIG else self.hash_desc(x) for x in targs(t)])  # (desc's J)
    if is_vtuple(t):
        return "V" + self.hash_desc(targs(t)[0])  # (its objects' too: H or P)
    if is_fset(t):
        # (desc's F, of its elements' hash descriptors: an H in them runs the program's __eq__ where
        # two frozensets compare, key_fx)
        return "F" + self.hash_desc(held(selem(t)))
    return self.desc(t, "==")

def gen_key_fx(self, kt: str) -> str:
    # Ins.x of a dict or set op on keys or elements of type kt: their descriptor where it holds an
    # object whose class's __hash__ and __eq__ run (H), or whose __repr__ a KeyError runs (P),
    # which RUNTIME's U? stands for, or a recursive alias's edge (R, RUNTIME's R?); else ""
    d = self.hash_desc(kt) if kt != "int" and kt != "str" and kt != "bytes" else ""
    return d if "H" in d or "R" in d or "A" in d or ("P" in d and self.key_repr(kt)) else ""

def gen_key_repr(self, t: str) -> bool:
    # may repr() of a key of type t run a __repr__ of the program (a KeyError's message)
    u = unopt(t)
    if u in self.classes:
        return len([c for c in self.hash_classes(u) if "__repr__" in c.methods]) > 0
    if self.key_union(u):
        return any(self.key_repr(x) for x in umembers(u))
    return (is_tuple(u) and any(self.key_repr(x) for x in targs(u))) or (is_fset(u) and self.key_repr(selem(u)))

def gen_dkey(self, k: Val, kt: str) -> Val:
    # a key to look up in a dict whose keys have type kt: one that may be None stays optional
    # (see nonekey), and a bool or a tuple with what CPython finds as such a key (lookable) is one
    # (a tuple of ints in the layout in which the dict holds it, key_hold: bigints.held)
    if none_key(kt):
        return self.none_dkey(k, kt)
    if k.t == "dyn" and kt in ["str", "float", "bytes"]:
        dyn_key_hash(self, k, kt)
    if is_tuple(unopt(k.t)) and held(narrow_type(kt)) != narrow_type(kt):
        return self.key_hold(k, narrow_type(kt))
    if is_tuple(k.t) and BIG in k.t and BIG not in kt:
        k = self.big_tuple_narrow(k)  # (a key holds 64-bit ints: bigints.py)
    k = self.big_opt_narrow(k)  # (and an int | None the box of one)
    if is_opt(k.t) and unopt(k.t) == kt:
        return k
    if k.t == "bool" and kt == "int":
        return self.as_int(k)  # (True is the key 1)
    if is_tuple(k.t) and k.t != kt and lookable(k.t, kt):
        return Val(k.v, kt)  # (a None where the keys hold a str finds none: runtime.c's hval)
    if is_vtuple(kt) and is_tuple(k.t):
        # (a runtime-length tuple's keys, #1460: a fixed tuple whose items it finds as the keys'
        # items, True as 1, becomes one, as its items are)
        ft = "tuple[" + ",".join([targs(kt)[0] for x in targs(k.t)]) + "]"
        if k.t != ft and lookable(k.t, ft):
            return self.coerce(Val(k.v, ft), kt)
    if is_sopt(k.t) and bool_for_int(unopt(k.t), kt):
        self.err(f"a {typestr(k.t)} key of a dict with {typestr(kt)} keys is supported by get() and in only, as CPython's KeyError would name it as the bool it is: test it with 'is not None' first")
    return self.coerce(k, kt)

def gen_none_dkey(self, k: Val, kt: str) -> Val:
    # dkey for keys of a type kt that holds None (none_key): k as a value of kt, which None is,
    # found as CPython finds it (hash(None) and identity). A tuple with what CPython finds as such
    # a key is one (lookable); a bool where the keys are ints that may be None is not looked up
    # (bool_for_int's cases take an int's table)
    if kt == "None":
        if k.t != "None":
            self.err(f"a {typestr(k.t)} is looked up among keys that are always None: only None is one")
        return k
    if (k.t == "None" or is_tuple(unopt(k.t))) and held(narrow_type(kt)) != narrow_type(kt):
        return self.key_hold(k, narrow_type(kt))
    if is_tuple(unopt(k.t)) and k.t != kt and unopt(k.t) != unopt(kt) and lookable(unopt(k.t), unopt(kt)):
        return Val(k.v, kt)  # (a None where the keys hold a str finds none: runtime.c's hval)
    if is_tuple(unopt(k.t)) and BIG in k.t and BIG not in kt:
        k = self.big_tuple_narrow(k)  # (a key holds 64-bit ints: bigints.py)
    k = self.big_opt_narrow(k)  # (and an int | None the box of one)
    if k.t == "bool" and unopt(kt) == "int":
        self.err(f"a bool is looked up among {typestr(kt)} keys, which CPython finds as the int it equals: convert the bool with int()")
    return self.coerce(k, kt)

def gen_bool_find(self, d: str, k: Val, key: str) -> str:
    # the entry of key k in dict d (key: k's slot as a key of d's type), where k holds a bool
    # and d's keys an int (bool_for_int): one that d does not hold raises CPython's KeyError
    # here, naming k as it is (KeyError: True), where the runtime's lookup would name the key
    # as the int it equals (KeyError: 1)
    e = self.rt("pys_dict_find", "i64", [f"ptr {d}", f"i64 {key}"])
    l1 = self.label()
    l2 = self.label()
    self.cbr(self.num_cmp('<', Val(e, "int"), Val('0', "int")).v, l1, l2)
    self.place(l1)
    self.key_error(k)
    self.place(l2)
    return e


def gen_int_any_lookup(self, d: Val, k: Val, get: bool) -> str:
    # An integer read of boxed keys can search without materializing the query's
    # identity. The pure probe stops before a comparison could run user code;
    # only that fallback boxes the original Val, retaining its binding/alias
    # identity. A missing getitem also falls back for the usual KeyError.
    e = self.rt("pys_dict_find_int_nobox", "i64", [f"ptr {d.v}", f"i64 {k.v}"])
    fast = self.label()
    slow = self.label()
    end = self.label()
    self.cbr(self.num_cmp(">=", Val(e, "int"), Val("0" if get else "-1", "int")).v, fast, slow)
    self.place(fast)
    value = self.rt("pys_dict_val", "i64", [f"ptr {d.v}", f"i64 {e}"]) if get else self.scalar("add", [Val(e, "int"), Val("1", "int")])
    ph = Ins("phi", "*" + targs(d.t)[1] if get and is_dict(d.t) else "int", "")  # (a value's packed slot, or a found flag)
    self.incoming(ph, value, self.cur)
    self.br(end)
    self.place(slow)
    key = self.to_slot(self.dkey(k, "dyn"))
    value = self.rt("pys_dict_getitem" if get else "pys_dict_has", "i64", [f"ptr {d.v}", f"i64 {key}"], self.key_fx("dyn"))
    self.incoming(ph, value, self.cur)
    self.br(end)
    self.place(end)
    return self.phi(ph)

def gen_int_key_entry(self, o: Val, k: Val, required: bool = False) -> str:
    # An Any query of a typed integer table retains its original type and hash.
    # The runtime compares against the stored integer, including wide values,
    # and restarts safely if a user's equality callback changes the table.
    fn = "pys_dict_int_find_any" if is_dict(o.t) else "pys_set_int_find_any"
    e = self.rt(fn, "i64", [f"ptr {o.v}", f"ptr {k.v}"])
    if required:
        missing = self.label()
        found = self.label()
        self.cbr(self.num_cmp("<", Val(e, "int"), Val("0", "int")).v, missing, found)
        self.place(missing)
        self.key_error(k)
        self.place(found)
    return e

def gen_dict_any_method(self, o: Val, m: str, args: list[Node]) -> Val:
    # get/pop/setdefault with an Any query of a typed integer dictionary. Values
    # keep their declared storage; only a missing setdefault stores the query,
    # and that store still checks for an exact integer.
    if len(args) not in [1, 2] or (m == "setdefault" and len(args) != 2) or any(a.kind in ["kw", "starred", "dstar"] for a in args):
        return Val("", "")
    if self.dyn_dry(args[0]) != "dyn":
        return Val("", "")
    kv = targs(o.t)
    k = self.expr(args[0], "")
    d = self.expr(args[1], kv[1]) if len(args) == 2 else Val("null", "None")
    vt = BIG if self.dict_int(o.t) else held(kv[1])
    has = m == "get" or len(args) == 2
    rt = self.optdefault(d, vt) if has and m != "setdefault" else vt
    default = self.coerce(d, rt) if has else Val("undef", rt)
    if m == "pop":
        # CPython's empty pop skips hashing the query, unlike get, [] and in.
        lookup = self.label()
        ready = self.label()
        ep = Ins("phi", "int", "")
        self.incoming(ep, "-1", self.cur)
        self.cbr(self.num_cmp("==", Val(self.mload("int", o.v), "int"), Val("0", "int")).v, ready, lookup)
        self.place(lookup)
        self.incoming(ep, self.int_key_entry(o, k), self.cur)
        self.br(ready)
        self.place(ready)
        e = self.phi(ep)
    else:
        e = self.int_key_entry(o, k)
    found = self.label()
    missing = self.label()
    end = self.label()
    ph = Ins("phi", rt, "")
    self.cbr(self.num_cmp(">=", Val(e, "int"), Val("0", "int")).v, found, missing)
    self.place(found)
    value = self.big_dict_value(o, e, True) if self.dict_int(o.t) else self.from_slot(self.rt("pys_dict_val", "i64", [f"ptr {o.v}", f"i64 {e}"]), vt)
    if m == "pop":
        self.rt("pys_dict_entry_del", "void", [f"ptr {o.v}", f"i64 {e}"])
    self.incoming(ph, self.coerce(value, rt).v, self.cur)
    self.br(end)
    self.place(missing)
    if m == "setdefault":
        key = self.key_coerce(k, "int")
        self.dict_put(o, key, self.key_slot(key), self.list_hold(d, kv[1]), kv)
    if has:
        self.incoming(ph, default.v, self.cur)
        self.br(end)
    else:
        self.key_error(k)
    self.place(end)
    result = Val(self.phi(ph), rt)
    if self.read_policy():
        return result
    if rt == BIG:
        return self.big_narrow(result)
    if rt == BIGOPT:
        return self.big_opt_narrow(result)
    return self.held_read(Val(result.v, narrow_type(rt)))

def gen_store_key(self, k: Val, kt: str) -> Val:
    # k as a key stored into a dict whose keys have type kt (d[k] = v, d[k] op= v, a display,
    # setdefault): a bool is rejected where the keys hold an int, as it is where an int is
    # stored, since CPython keeps a key it adds as it is, which prints as True, not 1 (it
    # looks up, pops and deletes the int key it equals: dkey)
    if bool_for_int(k.t, kt):
        self.err(f"a {typestr(k.t)} key is stored into a dict with {typestr(kt)} keys, where CPython keeps a key it adds as the bool it is (True, not 1): convert the bool with int()")
    return self.list_hold(k, kt) if held(narrow_type(kt)) != narrow_type(kt) else self.coerce(k, kt)  # (a tuple of ints as the dict holds it: bigints.held)

def gen_store_elem(self, k: Val, et: str) -> Val:
    # k as an element added to a set whose elements have type et (s.add(k), a display, a
    # comprehension): as store_key, a bool is rejected where the elements are ints
    if bool_for_int(k.t, et):
        self.err(f"a {typestr(k.t)} element is added to a set of {typestr(et)} elements, where CPython keeps an element it adds as the bool it is (True, not 1): convert the bool with int()")
    return self.list_hold(k, et) if held(narrow_type(et)) != narrow_type(et) else self.coerce(k, et)  # (a tuple of ints as the set holds it: bigints.held)

def gen_nonekey(self, k: Val, none: str, fn: str, av: list[str], x: str, kt: str, dt: str = "", t: str = "") -> str:
    # the slot fn(av) returns, a dict lookup of key k (x: key_fx of the dict's keys, of type kt; t:
    # the slot's type, where its builder gives it: gen_rt); a key that is None is in no dict whose
    # keys cannot be None (none_key: one whose keys can looks None up as any key): the result is
    # then the slot none, or with none "" KeyError: None. dt: the dict's type, which types that
    # slot where none is given and its builder gives no type
    if fn in ["pys_dict_getitem", "pys_dict_entry", "pys_dict_pop", "pys_dict_del"]:
        self.bytes_lookup(k, kt, "pys_dict_has", av, x)  # (a bytes key's KeyError: exceptions.py)
    if not is_opt(k.t) or none_key(kt):
        return self.rt(fn, "i64", av, x, t)
    if none == "":
        self.guard(self.ptr_cmp('==', k, Val('null', 'None')).v, "KeyError: None")
        return self.rt(self.dict_key_fn(fn, k), "i64", self.keyed(k, av), x, t)
    l1 = self.label()
    l2 = self.label()
    l3 = self.label()
    self.cbr(self.ptr_cmp('==', k, Val('null', 'None')).v, l1, l2)
    self.place(l2)
    name = self.dict_key_fn(fn, k)
    r = self.rt(name, "i64", self.keyed(k, av), x, t)
    e2 = self.cur
    self.br(l3)
    self.place(l1)
    self.br(l3)
    self.place(l3)
    # (the type of the word fn returns from this dict, as Gen.instantiate types the call: the type
    # its builder gives (t), else its signature's with S the dict's type; not the signature's *V,
    # whose type variable only an rt op may name, and which a class V would name)
    bound: dict[str, str] = {}
    rt_bind("S", dt, bound, False)
    ph = Ins("phi", t if t != "" else rt_subst(self.rtfns[self.runtime(name)].sig[0], bound), "")
    self.incoming(ph, none, l1)
    self.incoming(ph, r, e2)
    return self.phi(ph)

def gen_keyed(self, k: Val, av: list[str]) -> list[str]:
    # the arguments av of a dict lookup by key k (av[1]), which is not None here: an int key
    # that may be None is the int its box holds, and a promoting int's (of a dict of int keys) is its
    # {lo, m}, which the function's twin takes (bigints.py's dict_key_fn)
    if k.t == BIGOPT:
        return [av[0]] + self.dict_key_args(self.big_unbox(k), "") + av[2:]
    if not is_sopt(k.t):
        return av
    return [av[0], "i64 " + self.to_slot(self.deref(k))] + av[2:]

def gen_none_arg(self, m: str, k: int) -> str:
    # what str method m (or file.write) raises for None as its argument k
    if m == "startswith" or m == "endswith":
        return f"TypeError: {m} first arg must be str or a tuple of str, not NoneType"
    if m == "partition" or m == "rpartition":
        return "TypeError: must be str, not NoneType"
    if m == "removeprefix" or m == "removesuffix" or m == "write":
        return f"TypeError: {m}() argument must be str, not None"
    return f"TypeError: {m}() argument {k} must be str, not None"

def gen_to_str(self, v: Val) -> Val:
    if self.dyn_policy(self.line) and self.refl_builtin_class(v.t) != "":
        return self.dyn_str(self.dyn_box(v))
    if self.refl_builtin_class(v.t) != "":
        v = self.class_value_builtin(v)  # (a builtin class named: its class object, <class 'int'>)
    t = v.t
    if t == "dyn":
        return self.dyn_str(v)  # (by its box's type: dynamic.py)
    if is_union(unopt(t)):
        return self.uop(v, "str")
    if t == "str":
        return v
    if is_kw(t):
        return self.kw_repr(v)
    if t == "int":
        return Val(self.rt("pys_str_int", "ptr", [f"i64 {v.v}"]), "str")
    if t == BIG:
        return self.big_str(v)
    if t == "float":
        return Val(self.rt("pys_str_float", "ptr", [f"double {v.v}"]), "str")
    if t == "bool":
        return Val(self.select(v.v, Val(self.sconst("True"), "str"), Val(self.sconst("False"), "str")), "str")
    if t == "None" or t == NONEVAR:
        return Val(self.sconst("None"), "str")  # (also a local that only None has reached so far: none_read)
    if self.bdecays(t, BSHOW):
        # (the builtin container's, which its class derives from; a set's names the class: builtin_bases.py)
        return bshown(self, v) if bset(self.bkind(t)) else self.to_str(self.bview(v))
    if t in self.classes:
        return self.obj_str(v, "__str__")
    if t == "opt[str]":
        return Val(self.select(self.ptr_cmp('==', v, Val('null', 'None')).v, Val(self.sconst("None"), "str"), Val(v.v, "str")), "str")
    if t == "exc":
        return Val(self.rt("pys_exc_str", "ptr", [f"ptr {v.v}"]), "str")
    if t == "exctype":
        return Val(self.rt("pys_exc_type", "ptr", [f"ptr {v.v}"]), "str")
    if is_clsval(unopt(t)):
        # (an ordinary class's class object, or None: runtime.py's repr of its record, <class 'M.Q'>)
        return Val(self.rt("pys_repr", "ptr", ["i64 " + self.to_slot(v), f"ptr {self.sconst(self.desc(t, 'repr'))}"]), "str")
    if t == "opt[exc]" or t == "opt[exctype]":
        # (an __exit__'s exception, or its class: str(e), or "None")
        ln = self.label()
        ls = self.label()
        end = self.label()
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, ln, ls)
        self.place(ls)
        r = self.to_str(self.deref(v))
        got = self.cur
        self.br(end)
        self.place(ln)
        self.br(end)
        self.place(end)
        ph = Ins("phi", "str", "")
        self.incoming(ph, r.v, got)
        self.incoming(ph, self.sconst("None"), ln)
        return Val(self.phi(ph), "str")
    return self.repr(v)

def gen_obj_str(self, v: Val, m: str) -> Val:
    # str()/repr() of an object through __str__/__repr__; None prints as "None". An exception
    # object's are those of its class (its ExcClass's: exc_helpers)
    if self.classes[v.t].tag > 0:
        # Select the concrete class before selecting __str__/__repr__ or object.__repr__:
        # a subclass may introduce the protocol where its static base has no method.
        cs = [c for c in self.classes.values() if c.tag > 0 and self.derives(c.name, v.t)]
        end = self.label()
        nonnull = self.label()
        start = self.cur
        ph = Ins("phi", "str", "")
        self.incoming(ph, self.sconst("None"), start)
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, nonnull)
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
            method = m if m in c.methods else "__repr__"
            if method in c.methods and c.methods[method].bad != "" and self.lenient:
                method = ""
            if method in c.methods:
                r = self.call_fn(c.methods[method], [Val(v.v, c.name)], [], direct=True)
            else:
                r = Val(self.rt("pys_default_repr", "ptr", [f"ptr {self.sconst(repr_name(c.name))}", f"ptr {v.v}"]), "str")
            if not self.term:
                self.incoming(ph, r.v, self.cur)
                self.br(end)
            if nxt != "":
                self.place(nxt)
        self.narrowed = narrow
        self.place(end)
        return Val(self.phi(ph), "str")
    ms = self.classes[v.t].methods
    exc = self.classes[v.t].exc != ""
    if m not in ms and not exc:
        m = "__repr__"
    if m in ms and ms[m].bad != "" and self.lenient:
        m = ""  # (see desc)
    if v.v in self.nn and exc:
        return Val(self.rt("pys_exc_ostr" if m == "__str__" else "pys_exc_orepr", "ptr", [f"ptr {v.v}"]), "str")
    if v.v in self.nn and m in ms:
        return self.call_fn(ms[m], [v], [])
    l1 = self.label()
    l2 = self.label()
    l3 = self.label()
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, l1, l2)
    self.place(l1)
    self.br(l3)
    self.place(l2)
    if exc:
        r = Val(self.rt("pys_exc_ostr" if m == "__str__" else "pys_exc_orepr", "ptr", [f"ptr {v.v}"]), "str")
    elif m in ms:
        r = self.call_fn(ms[m], [v], [])
    else:
        r = Val(self.rt("pys_default_repr", "ptr", [f"ptr {self.sconst(repr_name(v.t))}", f"ptr {v.v}"]), "str")
    e2 = self.cur
    self.br(l3)
    self.place(l3)
    ph = Ins("phi", "str", "")
    self.incoming(ph, self.sconst("None"), l1)
    self.incoming(ph, r.v, e2)
    return Val(self.phi(ph), "str")

def gen_obj_hash(self, v: Val) -> Val:
    # hash(v) of an object as CPython takes it from its class (hash_kind): object's identity hash,
    # the class's __hash__ (-1 is -2, as in slot_tp_hash), or TypeError: unhashable type; None's
    # is a constant
    cs = self.hash_classes(v.t)
    end = self.label()
    ph = Ins("phi", "int", "")
    if v.v not in self.nn:
        some = self.label()
        self.incoming(ph, str(0xFCA86420), self.cur)
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, some)
        self.place(some)
    tag = self.mload('int', v.v) if len(cs) > 1 else ""
    narrow = dict(self.narrowed)
    for i in range(len(cs)):
        c = cs[i]
        nxt = self.label() if i + 1 < len(cs) else ""
        if nxt != "":
            arm = self.label()
            self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(c.tag), "int")).v, arm, nxt)
            self.place(arm)
        self.narrowed = dict(narrow)
        k = self.hash_kind(c.name)
        if k == "id":
            r = Val(self.rt("pys_hash_id", "i64", [f"ptr {v.v}"]), "int")
        elif k == "user":
            h = self.call_fn(c.methods["__hash__"], [Val(v.v, c.name)], [], direct=True)
            h = self.big_hashed(h) if h.t == BIG else self.as_int(h)
            r = Val(self.select(self.num_cmp('==', h, Val('-1', 'int')).v, Val('-2', 'int'), h), "int")
        else:
            self.raise_("TypeError", self.sconst(f"unhashable type: '{own_name(c.name)}'"))
            r = Val("0", "int")
        if not self.term:
            self.incoming(ph, r.v, self.cur)
            self.br(end)
        if nxt != "":
            self.place(nxt)
    self.narrowed = narrow
    self.place(end)
    if len(ph.a) == 0:
        self.unreachable()
        return Val("0", "int")
    return Val(self.phi(ph), "int")

def gen_hash_value(self, v: Val) -> Val:
    # hash(v): CPython's where its own does not change from run to run (an int's, a float's, a
    # tuple's of such items: runtime.c's hitem), a str's (and a bytes's) the dict's hash of it;
    # TypeError for an unhashable type, as CPython's
    t = v.t
    if self.is_iface(t):
        return self.iface_hash(v)  # (its object's: interfaces.py)
    if is_tuple(t) and self.iface_held(t):
        return self.big_tuple_hash(v)  # (CPython's tuplehash of its items' hashes, an interface's object's among them)
    if t == "dyn":
        return self.dyn_hash(v)  # (by its box's type: dynamic.py)
    if t == BIG:
        return self.big_hash(v)  # (CPython's, as hint gives a 64-bit int's: bigints.py)
    if t == BIGOPT:
        return self.big_opt_hash(v)  # (None's, or a promoting int's: bigints.py)
    if is_tuple(t) and BIG in t and big_tree(t) and self.hashable(t):
        # (of promoting ints, whose items runtime.c's hitem reads: desc's J)
        return Val(self.rt("pys_hash", "i64", ["i64 " + self.to_slot(v, True), f"ptr {self.sconst(self.hash_desc(t))}"]), "int")
    if is_tuple(t) and BIG in t:
        return self.big_tuple_hash(v)  # (of promoting ints, item by item: bigints.py)
    if self.bkind(t) == "frozenset" and "__hash__" not in self.classes[t].methods and "__hash__" not in self.classes[t].ftypes and not self.unhashable(t):
        return self.hash_value(self.bview(v))  # (frozenset's hash of the object's table: builtin_bases.py)
    if self.key_class(t):
        return self.obj_hash(v)
    if t == "None":
        return Val(str(0xFCA86420), "int")
    if is_list(t) or is_dict(t) or (is_set(t) and not is_fset(t)):
        self.raise_("TypeError", self.sconst(f"unhashable type: '{tname(t)}'"))
        return Val("0", "int")
    if t in self.nts and "__hash__" not in self.classes[t].methods:
        # (a NamedTuple's: tuple's __hash__ of its fields, also where its class defines __eq__,
        # which typing.NamedTuple sets after it makes the class, so that __hash__ stays tuple's)
        return self.hash_value(self.ntup(v))
    if t in self.nts:
        return self.obj_hash(v)  # (its class's own __hash__)
    if self.hash_union(t):
        return self.union_hash(v)  # (its member's, an object's among them, by the box's tag)
    if is_tuple(t) and not self.hashable(t) and self.hash_items(t):
        return self.big_tuple_hash(v)  # (CPython's tuplehash of its items' hashes, such a union's among them)
    if not self.hashable(t):
        self.err(f"hash() of {typestr(t)} is not supported")
    return Val(self.rt("pys_hash", "i64", ["i64 " + self.to_slot(v), f"ptr {self.sconst(self.hash_desc(t))}"]), "int")

def gen_hash_union(self, t: str) -> bool:
    # is t a union (or one | None) that holds objects, alone or beside numbers and strs, whose
    # members hash() takes each: its hash is its member's (union_hash). Not a complex number's
    # union, nor one that holds a NamedTuple, an exception or an interface's object
    u = unopt(t)
    if not is_union(u) or self.scalar_union(u):
        return False
    return all([m in ["int", "float", "bool", "str"] or (m != COMPLEXC and self.key_class(m)) for m in umembers(u)])

def gen_hash_items(self, t: str) -> bool:
    # does hash() take each item of tuple t, a union that holds objects (hash_union) among them,
    # also in a tuple among them: items that runtime.c's walk of a descriptor does not hash
    return is_tuple(t) and all([self.hashable(x) or self.hash_union(x) or self.hash_items(x) for x in targs(t)])

def gen_union_hash(self, v: Val) -> Val:
    # hash(v) of a union that holds objects (hash_union): the hash of the value its box holds,
    # chosen by the tag as usplit chooses a builtin's call, so an object's is its class's
    # (obj_hash) and a number's or a str's is what hash() of it alone gives; None's where the
    # box is null, as it is for an object that is None
    u = Val(v.v, unopt(v.t)).identity(v) if is_opt(v.t) else v
    members = umembers(u.t)
    end = self.label()
    ph = Ins("phi", "int", "")
    if is_opt(v.t) or v.v not in self.nn:
        some = self.label()
        self.incoming(ph, str(0xFCA86420), self.cur)
        self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, end, some)
        self.place(some)
    narrow = dict(self.narrowed)
    for j in range(len(members)):
        hit = self.label()
        miss = self.label() if j + 1 < len(members) else ""
        if miss == "":
            self.br(hit)
        else:
            self.cbr(self.utest(u, [members[j]], False), hit, miss)
        self.place(hit)
        self.narrowed = dict(narrow)
        r = self.hash_value(self.uget(u, members[j]))
        if not self.term:
            self.incoming(ph, r.v, self.cur)
            self.br(end)
        if miss != "":
            self.place(miss)
    self.narrowed = narrow
    self.place(end)
    if len(ph.a) == 0:
        self.unreachable()
        return Val("0", "int")
    return Val(self.phi(ph), "int")

def gen_hashable(self, t: str) -> bool:
    # can hash() take a value of type t (but an object's, obj_hash): a number, a str, None, an
    # object, a frozenset (runtime.c's hfset, of the hashes its table keeps) or a tuple of such
    # items, or one of these that may be None; a union of numbers and strs
    u = unopt(t)
    if u == "int" or u == BIG or u == "bool" or u == "float" or u == "str" or u == "bytes" or u == "None" or u == "exctype" or is_clsval(u) or self.key_class(u):
        return True
    if is_fset(u):
        return self.elem_problem(selem(u)) == ""
    if is_union(t) and self.scalar_union(t):
        return True  # (an int | float, as a float field that was given an int is: its member's, runtime.c's hitem)
    return (is_tuple(u) or is_vtuple(u)) and all(self.hashable(x) for x in targs(u))

def gen_repr(self, v: Val) -> Val:
    if self.dyn_policy(self.line) and self.refl_builtin_class(v.t) != "":
        return self.dyn_repr(self.dyn_box(v))
    if self.refl_builtin_class(v.t) != "":
        v = self.class_value_builtin(v)  # (a builtin class named: its class object, <class 'int'>)
    if is_kw(v.t):
        return self.kw_repr(v)
    if v.t == BIG:
        return self.big_str(v)  # (an int's repr is its str: bigints.py)
    if v.t == BIGOPT:
        return self.big_opt_str(v)  # (None, or a promoting int: bigints.py)
    if is_tuple(v.t) and BIG in v.t and big_tree(v.t):
        # (of promoting ints, whose items runtime.py's repr reads: desc's J)
        return Val(self.rt("pys_repr", "ptr", ["i64 " + self.to_slot(v, True), f"ptr {self.sconst(self.desc(v.t, 'repr'))}"]), "str")
    if is_tuple(v.t) and BIG in v.t:
        return self.big_tuple_repr(v)  # (of promoting ints, item by item: bigints.py)
    if self.reference_union(v.t):
        return self.refl_union_str(v, "__repr__")  # (each class's: reflection.py)
    if self.object_union(v.t):
        return self.uop(v, "repr")  # (the member's: unions.py)
    if self.bdecays(v.t, BREPR):
        # (the builtin container's, which its class derives from; a set's names the class: builtin_bases.py)
        return bshown(self, v) if bset(self.bkind(v.t)) else self.repr(self.bview(v))
    if v.t in self.classes:
        return self.obj_str(v, "__repr__")
    if v.t == "None" or v.t == NONEVAR:
        return Val(self.sconst("None"), "str")
    if v.t == "file":
        self.err(f"cannot convert {v.t} to str")
    if v.t == "exc":
        return Val(self.rt("pys_exc_repr", "ptr", [f"ptr {v.v}"]), "str")
    if unopt(v.t) == "exctype" or is_clsval(unopt(v.t)):
        return self.to_str(v)  # (a class's repr is its str)
    return Val(self.rt("pys_repr", "ptr", ["i64 " + self.to_slot(v), f"ptr {self.sconst(self.desc(v.t, 'repr'))}"]), "str")
