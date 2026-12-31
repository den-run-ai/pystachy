"""Ircheck component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.class_proof import ClassProof
from src.pystachy_compiler.diagnostics import IRCHECK_ERROR, CheckFailed, check_begin, check_end, check_found, dynamic_program, fail, int_lists, int_program
from src.pystachy_compiler.dynamic_proof import DynamicProof, DynTypes
from src.pystachy_compiler.ir import OPERAND_PARAM, OPERAND_SLOT, OPERAND_VALUE, Blk, IFn, Ins, Loop, digits, merged_blocks, operand_kind, param_name, slot_register, tmpname, value_definitions
from src.pystachy_compiler.scalar_ir import SCALAR_INTS
from src.pystachy_compiler.structure import Structure
from src.pystachy_compiler.symbols import ClassInfo
from src.pystachy_compiler.dataflow import live_values
from src.pystachy_compiler.union_proof import UnionProof, private_optional_reads, simple_union_proof
from src.pystachy_compiler.union_state import LiveAt
from src.pystachy_compiler.specs import BIG, BIGOPT, CAST_KINDS, CONTAINER_STORES, EMPTYFS, FX, FXALL, FXBIT, GENRET, ICMP, IROPS, LIST_READS, LIST_WRITES, NONEVAR, RAWR, RAWW, RTPTR, RUNTIME, TYPE_CLASSES
from src.pystachy_compiler.specs import OPS, OP_ENTRY, OP_FIELDS, OP_INVOKE, OP_K, OP_LABELS, OP_MAX, OP_MIN, OP_OPERAND_TYPES, OP_PER_OPERAND, OP_RESULT_TYPE, OP_S, OP_T, OP_TEMPS, OP_X, RESULT_NUMBERS
from src.pystachy_compiler.utils import RT_VARS, atomic_dict, atomic_list, container_store_error, cret, gelem, generator_identity, identity_abi, promise_identity, is_coro, is_dict, is_gen, is_handle, is_list, is_opt, is_set, is_tuple, is_union, list_read_error, list_receiver_error, list_write_error, lt, numeric_identity, packed_item, rt_generic, rt_instance_error, same_kind, targs, tslots, umembers, unopt

class EffectSummaries:
    # One compilation's completed function contexts. FnInfo retains each context's parameter
    # and return types; these summaries retain its effects and direct call dependencies. A
    # missing/indirect callee contributes FXALL, never the empty mask used by a proven pure
    # function. Indices are stable while the program's optimization passes run.
    def __init__(self):
        self.direct: list[int] = []
        self.calls: list[list[int]] = []
        self.fx: list[int] = []
        self.reused = 0
        self.invalidated = 0
        self.edge_visits = 0
        self.edge_bound = 0

    def update(self, direct: list[int], calls: list[list[int]]) -> None:
        # Rebuild the reverse graph, then invalidate changed contexts and their callers.
        # Resetting that closure to local effects also handles REMOVED effects and cycles:
        # simply OR-ing new effects into an old summary would retain obsolete facts forever.
        n = len(direct)
        callers: list[list[int]] = []
        for j in range(n):
            callers.append([])
        for j in range(n):
            for c in calls[j]:
                callers[c].append(j)
        fresh = len(self.fx) != n
        if fresh:
            self.fx = [0] * n
        dirty: list[bool] = [False] * n
        affected: list[int] = []
        for j in range(n):
            if fresh or direct[j] != self.direct[j] or calls[j] != self.calls[j]:
                dirty[j] = True
                affected.append(j)
        head = 0
        while head < len(affected):
            c = affected[head]
            head += 1
            for j in callers[c]:
                if not dirty[j]:
                    dirty[j] = True
                    affected.append(j)
        self.invalidated = len(affected)
        self.reused = n - self.invalidated
        self.edge_visits = 0
        self.edge_bound = 0
        for j in affected:
            self.fx[j] = direct[j] & ~FXBIT["N"]  # (every letter but an op's own: wB too, which FXALL leaves to the raw writes)
            self.edge_bound += (len(FX) - 1) * len(callers[j])
        # Unchanged callees already have complete summaries. Dirty callees propagate below.
        pending: list[int] = []
        queued: list[bool] = [False] * n
        for j in affected:
            for c in calls[j]:
                if not dirty[c]:
                    self.fx[j] |= self.fx[c]
            if self.fx[j] != 0:
                pending.append(j)
                queued[j] = True
        head = 0
        while head < len(pending):
            c = pending[head]
            head += 1
            queued[c] = False
            for j in callers[c]:
                self.edge_visits += 1
                m = self.fx[j] | self.fx[c]
                if m != self.fx[j]:
                    self.fx[j] = m
                    if not queued[j]:
                        pending.append(j)
                        queued[j] = True
        # There are only len(FX)-1 summary bits, each added at most once to a dirty
        # function: at most that many visits per reverse edge. Propagation uses neither
        # recursion nor an iteration cutoff.
        self.direct = [m for m in direct]
        self.calls = [[c for c in cs] for cs in calls]


def big_digits(d: str) -> bool:
    # may a value of descriptor d hold an int whose repr runtime.c's walks write from its digits, in
    # a program whose lists, dicts and sets of ints hold promoting ints (int_lists): a list's int
    # (Li), a set's (Si, Fi) or a dict's (D, its value: any dict whose descriptor holds an int),
    # whose repr raises CPython's ValueError past 4300 digits (digits_deep)
    return "Li" in d or "Si" in d or "Fi" in d or ("D" in d and "i" in d)


def has_machine_union_tag(fn: IFn) -> bool:
    # A machine pointer annotation alone says nothing about its source. Recognize
    # union boxes from parameter and result declarations, not narrowed operands.
    # Only functions with an integer machine load need this scan.
    sources: dict[str, bool] = {}
    for n in range(len(fn.f.ptypes)):
        t = fn.f.ptypes[n]
        if is_union(t[4:-1] if is_opt(t) else t):
            sources["%a" + str(n)] = True
    for b in fn.blocks:
        for i in b.code:
            if len(i.r) == 1 and is_union(i.t[4:-1] if is_opt(i.t) else i.t):
                sources["%t" + str(i.r[0])] = True
    if len(sources) == 0:
        return False
    for b in fn.blocks:
        for i in b.code:
            if i.op == "mach.load" and i.t == "int" and i.a[0].v in sources:
                return True
    return False


def op_shape_error(i: Ins, entry: bool) -> str:
    # What its row of the operation table (specs.OPS) says of i's shape, or "": its place (entry
    # is whether it is among a function's slots), its operand and label counts, and the fields
    # it may set. Its result count is Gen.nums', which reads a call's from its signature.
    op = i.op
    if OP_ENTRY[op] != entry:
        return f"{op} in a block, where entry storage belongs among the slots" if OP_ENTRY[op] else f"{op} among the slots"
    n = len(i.a)
    if n < OP_MIN[op] or (OP_MAX[op] >= 0 and n > OP_MAX[op]):
        return f"{op} with {n} operands, where the operation table has {OPS[op].split('|')[1]}"
    rule = OP_LABELS[op]
    m = len(i.b)
    if (m != n) if rule == OP_PER_OPERAND else (m != 0 and m != 2) if rule == OP_INVOKE else m != rule:
        return f"{op} with {m} labels, where the operation table has {OPS[op].split('|')[3]}"
    fields = OP_FIELDS[op]
    field = "t" if i.t != "" and fields & OP_T == 0 else "s" if i.s != "" and fields & OP_S == 0 else "k" if i.k != 0 and fields & OP_K == 0 else "x" if i.x != "" and fields & OP_X == 0 else ""
    if field != "":
        # (the row's fields, by their names: t, s:operator)
        named = ", ".join(OPS[op].split("|")[4].split())
        return f"{op} sets {field}, where its row of the operation table names {named or 'no field'}"
    return ""


# the element types a runtime-length tuple holds besides objects of declared classes (Gen.vtuple_holds)
VTUPLE_ELEMS: list[str] = ["int", "float", "bool", "str", "dyn", "opt[int]", "opt[float]", "opt[bool]", "opt[str]", "opt[dyn]"]


def native_type(t: str, classes: dict[str, ClassInfo]) -> bool:
    # a Python value's native type (specs.TYPE_CLASSES): no machine type (%), address (&), packed
    # slot (*) or descriptor (#), and a runtime type variable only where a class has its name
    return t != "" and not t.startswith("%") and not t.startswith("&") and not t.startswith("*") and t != "#" and (t not in RT_VARS or t in classes)


FIXED_TUPLES: dict[str, bool] = {}


def fixed_tuple(t: str) -> bool:
    # a fixed tuple's type: every item's type given, none a runtime length (...); found once for
    # each type, as the verifier asks of the same types in every function and pass (#1644)
    if t in FIXED_TUPLES:
        return FIXED_TUPLES[t]
    ok = False
    if is_tuple(t) and t.endswith("]") and t.count("[") == t.count("]"):
        ts = targs(t)
        ok = "" not in ts and "..." not in ts
    FIXED_TUPLES[t] = ok
    return ok


def packed_of(p: str, t: str) -> bool:
    # is type p the packed slot *t, without making the string "*" + t (#1644)
    return len(p) == len(t) + 1 and p.startswith("*") and p.endswith(t)


def union_members(u: str, classes: dict[str, ClassInfo]) -> list[str]:
    # the members of a nonoptional closed union: two or more, each a distinct native value type,
    # and none None, optional or a union; [] for any other type
    ms = umembers(u) if is_union(u) and u.endswith("]") else []
    if len(ms) < 2:
        return []
    for j in range(len(ms)):
        m = ms[j]
        if m == "None" or is_opt(m) or is_union(m) or m.count("[") != m.count("]") or ms.index(m) != j or not native_type(m, classes):
            return []
    return ms


def name_end(c: str, at: int) -> int:
    # where the name of a type variable or class that starts at c[at] ends
    while at < len(c) and (c[at].isalnum() or c[at] == "_"):
        at += 1
    return at


def constraint_parts(c: str) -> list[str]:
    # constraint c of a types column by its parts: the text before its variable, the variable's
    # name ("" for none), the class given after the name ("" for none) and the text after them
    v = c.find("$")
    if v < 0:
        return [c, "", "", ""]
    e = name_end(c, v + 1)
    if e < len(c) and c[e] == ":":
        k = name_end(c, e + 1)
        return [c[:v], c[v + 1 : e], c[e + 1 : k], c[k:]]
    return [c[:v], c[v + 1 : e], "", c[e:]]


def read_constraints() -> dict[str, list[str]]:
    # the parts of each constraint that the operation table's types columns hold (constraint_parts)
    parts: dict[str, list[str]] = {}
    for op in OP_OPERAND_TYPES:
        for c in OP_OPERAND_TYPES[op] + [OP_RESULT_TYPE[op]]:
            if c not in parts:
                parts[c] = constraint_parts(c)
    return parts


def read_kinds() -> dict[str, dict[str, str]]:
    # each op's variables' classes, given at any of the names its row has for them
    kinds: dict[str, dict[str, str]] = {}
    for op in OP_OPERAND_TYPES:
        kinds[op] = {}
        for c in OP_OPERAND_TYPES[op] + [OP_RESULT_TYPE[op]]:
            p = CONSTRAINT_PARTS[c]
            if p[1] != "" and (p[2] != "" or p[1] not in kinds[op]):
                kinds[op][p[1]] = p[2]
    return kinds


# The operation table's types columns, read once (op_type_error): each constraint's parts, and
# each op's variables' classes
CONSTRAINT_PARTS: dict[str, list[str]] = read_constraints()
OP_KINDS: dict[str, dict[str, str]] = read_kinds()


def branches_to(labels: list[str], sfrom: list[int], j: int, label: str) -> bool:
    # is label one of block j's successors, labels[sfrom[j]:sfrom[j + 1]] (gen_verify)
    for x in range(sfrom[j], sfrom[j + 1]):
        if labels[x] == label:
            return True
    return False


def holds_index(table: dict[str, int], k: int) -> bool:
    # is k one of table's numbers (k in table.values(), without making their list, #1644)
    for name in table:
        if table[name] == k:
            return True
    return False


def addresses(a: str, t: str) -> bool:
    # is a the address type &t (a == "&" + t, without making it, #1644)
    return len(a) == len(t) + 1 and a.startswith("&") and a.endswith(t)


def label_above(l: str, n: int) -> bool:
    # is label l, an L and its number, numbered above n: the number read in place (int(l[1:])
    # copies it, and the verifier reads every block's label after each pass, #1644)
    if not digits(l, 1, len(l)):
        return int(l[1:]) > n  # (int() reads it, or raises, as it did)
    v = 0
    for j in range(1, len(l)):
        v = v * 10 + ord(l[j]) - 48
        if v > n:
            return True
    return False


# Each constraint's inner part of each type it has met (constraint_inner), made once: the
# verifier checks every op's types after each pass, and the same types recur (#1644)
INNERS: dict[str, dict[str, str]] = {}


def constraint_inner(c: str, t: str) -> str:
    # the part of type t that constraint c's variable stands for: t without the text before and
    # after the variable, or "" where t is not that text around one type or more
    p = CONSTRAINT_PARTS[c]
    prefix = p[0]
    suffix = p[3]
    if prefix == "" and suffix == "":
        return t
    if c not in INNERS:
        INNERS[c] = {}
    if t not in INNERS[c]:
        inner = ""
        if len(t) > len(prefix) + len(suffix) and t.startswith(prefix) and t.endswith(suffix):
            inner = t[len(prefix) : len(t) - len(suffix)]
        INNERS[c][t] = inner
    return INNERS[c][t]


def placed(j: int) -> str:
    # where a types column's variable was bound: operand j, or the result where j < 0
    return "the result" if j < 0 else f"operand {j}"


class OpTypes:
    # The types column's check of a function's ops (specs.OPS, op_type_error): its declared
    # classes, and the closed unions found so far, each validated once, whose members the union
    # proofs read. Per op: each variable's class (kinds, OP_KINDS's), its type (bound) and where
    # that is (an operand's position, -1 for the result).
    def __init__(self, fn: IFn, classes: dict[str, ClassInfo], unions: dict[str, list[str]]):
        self.fn = fn
        self.classes = classes
        self.unions = unions
        self.kinds: dict[str, str] = {}
        self.bound: dict[str, str] = {}
        self.where: dict[str, int] = {}

    def admits(self, name: str, t: str) -> bool:
        # whether type t is of the type class name (specs.TYPE_CLASSES)
        native = native_type(t, self.classes)
        if name == "any":
            return True
        if name == "native":
            return native
        if name == "scalar":
            return (native and t != "None") or t == "%ptr" or t == "%byte" or t == "%i32" or t == "%slot" or (t.startswith("*") and native_type(t[1:], self.classes))
        if name == "packed":
            return t == "%slot" or (t.startswith("*") and native_type(t[1:], self.classes))
        if name == "machine":
            return (native and t != "None") or t == "%ptr" or t == "%byte" or t == "%i32" or t == "%slot" or (t.startswith("*") and native_type(t[1:], self.classes))
        if name == "ref":
            return native and (t == "None" or lt(t) == "ptr")
        if name == "kept":
            # (which slot the address is, op_type_error's keep rule decides)
            return (native and (t == "None" or lt(t) == "ptr")) or (t.startswith("&") and native_type(t[1:], self.classes))
        if name == "number":
            return t == "int" or t == "float"
        if name == "numeric":
            return t == "bool" or t == "int" or t == "float"
        if name == "arith":
            return t in SCALAR_INTS or t == "float"
        if name == "bits":
            return t in SCALAR_INTS or t == "float" or t == "%ptr"
        if name == "union":
            if t not in self.unions:
                ms = union_members(t, self.classes)
                if len(ms) == 0:
                    return False
                self.unions[t] = ms
            return True
        if name == "ftuple":
            return fixed_tuple(t)
        if name == "class":
            return t in self.classes
        if name == "layout":
            return t in self.classes or fixed_tuple(t)
        if name == "velem":
            if t in VTUPLE_ELEMS:
                return True
            # (or objects of declared classes, also of a union of them: Gen.vtuple_holds)
            for m in umembers(t) if is_union(t) else [t]:
                if m not in self.classes:
                    return False
            return True
        if name == "item":
            return list_receiver_error("list[" + t + "]") == ""
        if name == "dictset":
            return is_dict(t) or is_set(t)
        if name == "gen":
            return is_handle(t)  # (a generator, or a coroutine: coroutines.py)
        if name == "return":
            # (or, in a function that returns opt[T] of a reference T, a T, whose pointer is its
            # value as null is None; and an empty container's whose types are not known yet,
            # Gen.holes, of the kind it returns)
            r = self.fn.f.ret
            some = unopt(r) if is_opt(r) and lt(unopt(r)) == "ptr" else r
            return t == r or t == some or ("?" in t and (same_kind(t, r) or same_kind(t, some)))
        fail(f"internal error: the operation table names {name}, which is no type class", 0)
        return False

    def need(self, c: str, t: str, place: int) -> str:
        # What constraint c of a types column asks for where type t is not that, or "". c is a
        # type, a type class, or a type around a variable ($T, *$T, list[$E]): the variable is
        # bound to its part of the first type it meets, which must be of its class, and later
        # each must be what that makes it. place: t's operand, -1 for the result
        p = CONSTRAINT_PARTS[c]
        name = p[1]
        if name == "":
            if c in TYPE_CLASSES:
                return "" if self.admits(c, t) else TYPE_CLASSES[c]
            return "" if t == c else c
        prefix = p[0]
        suffix = p[3]
        inner = constraint_inner(c, t)
        if self.bound[name] != "":
            # (t is prefix + the variable's type + suffix where its inner part is that type)
            if inner == self.bound[name]:
                return ""
            want = self.bound[name] if prefix == "" and suffix == "" else prefix + self.bound[name] + suffix
            return f"{want} (${name} is {self.bound[name]} at {placed(self.where[name])})"
        kind = self.kinds[name]
        if inner == "" or (kind != "" and not self.admits(kind, inner)):
            what = TYPE_CLASSES[kind] if kind != "" else "a type"
            return what if prefix == "" and suffix == "" else f"{prefix}${name}{suffix}, ${name} {what}"
        self.bound[name] = inner
        self.where[name] = place
        return ""


def op_type_error(check: OpTypes, i: Ins) -> str:
    # What the types column of i's row (specs.OPS) says of its operand and result types, or "".
    # Its last operand constraint holds for any further operands, and a variable's class may be
    # given at any of its names. (An rt, call, icall or init op is built to its signature.)
    if i.op not in OP_OPERAND_TYPES:
        return ""
    cs = OP_OPERAND_TYPES[i.op]
    result = OP_RESULT_TYPE[i.op]
    check.kinds = OP_KINDS[i.op]
    # Each variable starts unbound for this instruction. Reuse the two tables across the
    # function; where is read only after need has bound the name and written its position.
    for name in check.kinds:
        check.bound[name] = ""
    for j in range(len(i.a) if len(cs) > 0 else 0):
        need = check.need(cs[j] if j < len(cs) else cs[len(cs) - 1], i.a[j].t, j)
        if need != "":
            return f"{i.op} operand {j} needs {need}, got {i.a[j].t or 'no type'}"
    if result != "":
        need = check.need(result, i.t, -1)
        if need != "":
            return f"{i.op} result needs {need}, got {i.t or 'no type'}"
    if i.op == "keep" and i.a[0].t.startswith("&") and not any([slot_register(s) == i.a[0].v for s in check.fn.slots]):
        # (a generator's keep holds its local's slot, #2154: no other address, which would keep
        # memory that no binding of the function owns)
        return f"keep operand 0 is the address {i.a[0].v}, where a keep names an address only of one of the function's own slots"
    return ""


def ref_type(t: str) -> bool:
    # is t a type whose value is a pointer: no machine type, address, packed slot or None
    return t != "" and not t.startswith("%") and not t.startswith("&") and not t.startswith("*") and lt(t) == "ptr"


def held_none(t: str) -> bool:
    # may a value first given None (NONEVAR, NONE_ITEM), whose None is a null pointer, be a t once
    # a later use decides its type (Gen.settle): a pointer, null for None, but a union's or a
    # dyn's box
    return ref_type(t) and t != "dyn" and not t.startswith("union[") and not t.startswith("opt[dyn")


def placeholder(t: str) -> bool:
    # does type t hold a placeholder of the frontend's: an empty container's (?, NONE_ITEM's
    # too) or a first None's (NONEVAR, which ends the type of a slot, address, packed slot or
    # value that holds it; inside another type it is a None-only location's), which a later
    # use decides (Gen.settle)
    return "?" in t or t.endswith(NONEVAR)


def type_view(self, a: str, b: str, generic: bool, parent: str) -> str:
    # The view of specs.TYPE_VIEWS that reads type a as type b, both of them perhaps inside a
    # type's brackets, or "": same, instance (a runtime type variable that names no class or, where
    # generic, any, stands for any one type; value_types reads placeholders), alias, optional or
    # class. generic:
    # an rt op defines the value or reads it, so the types may be its signature's; parent: the
    # name of the type whose brackets hold them, "" for none
    if a == b:
        return "same"
    if (a in RT_VARS and (generic or a not in self.classes)) or (b in RT_VARS and (generic or b not in self.classes)):
        return "instance"
    if (a == "str" and b == "bytes") or (a == "bytes" and b == "str") or (a == "exc" and b == "exctype") or (a == "exctype" and b == "exc"):
        return "alias"
    if (a.startswith("rec[") and a[4:-1] in self.recursive and self.recursive[a[4:-1]] == b) or (b.startswith("rec[") and b[4:-1] in self.recursive and self.recursive[b[4:-1]] == a):
        return "alias"
    if b.startswith("rec[") and b[4:-1] in self.recursive and is_union(unopt(a)):
        # A smaller closed union stores the same tag and payload in a recursive
        # value slot. The alias must admit every incoming member, including None.
        target = self.recursive[b[4:-1]]
        if is_union(unopt(target)) and (not is_opt(a) or is_opt(target)):
            members = umembers(unopt(target))
            if all([m in members for m in umembers(unopt(a))]):
                return "alias"
    if parent != "" and ((a == "int" and b == BIG) or (a == BIG and b == "int")):
        return "alias"
    if parent == "tuple" and a == "bool" and b == "int":
        return "alias"
    if (a == EMPTYFS and is_set(b)) or (b == EMPTYFS and is_set(a)):
        return "alias"
    if (a.startswith("*") and b.startswith("*")) or (a.startswith("&") and b.startswith("&")):
        return type_view(self, a[1:], b[1:], generic, parent)
    if a == "None" and (is_opt(b) or ref_type(b)):
        return "optional"
    if is_opt(b) and not is_opt(a) and ref_type(a) and type_view(self, a, unopt(b), generic, parent) != "":
        return "optional"
    if is_opt(a) and not is_opt(b) and ref_type(b) and type_view(self, unopt(a), b, generic, parent) != "":
        return "optional"
    if builtin_view(self, a, b, generic, parent) or builtin_view(self, b, a, generic, parent):
        return "builtin base"
    if related(self, a, b):
        return "class"
    if is_union(a) and is_union(b):
        ms = umembers(b)
        for m in umembers(a):
            if m in ms:
                return "class"
    ha = a.find("[")
    hb = b.find("[")
    if ha <= 0 or hb <= 0 or not a.endswith("]") or not b.endswith("]") or a.startswith("fn[") or b.startswith("fn["):
        return ""
    na = a[:ha]
    nb = b[:hb]
    keyed = parent == "" and ((na == "tuple" and nb == "kw") or (na == "kw" and nb == "tuple"))
    if na != nb and not keyed and not (is_set(a) and is_set(b)):
        return ""
    xs = targs(a)
    ys = targs(b)
    if na == "gen" and nb == "gen" and len(xs) > 0 and len(ys) > 0:
        # (a generator, typed by what it yields and perhaps by what it returns)
        xs = xs[:1]
        ys = ys[:1]
    if len(xs) != len(ys):
        return ""
    view = "same" if na == nb else "alias"
    for j in range(len(xs)):
        # (a keyword record's item is name:type)
        x = xs[j][xs[j].find(":") + 1 :] if keyed and na == "kw" else xs[j]
        y = ys[j][ys[j].find(":") + 1 :] if keyed and nb == "kw" else ys[j]
        v = type_view(self, x, y, generic, na)
        if v == "":
            return ""
        if view == "same":
            view = v
    return view


def builtin_view(self, c: str, t: str, generic: bool, parent: str) -> bool:
    # is c a class deriving from a builtin container (builtin_bases.py) and t that container's type,
    # list[T], dict[K, V], set[T] or frozenset[T] (either for a set's table), as Gen.bview reads its objects: by its items' types too, once the
    # frontend has decided them (Gen.bbase)
    k = self.bkind(c)
    if not ((k == "list" and is_list(t)) or (k == "dict" and is_dict(t)) or ((k == "set" or k == "frozenset") and is_set(t))):
        return False
    o = self.classes[c].origin if self.classes[c].origin != "" else c
    b = self.bsub[o] if o in self.bsub else ""
    return b == "" or "?" in b or type_view(self, b, t, generic, parent) != ""


def related(self, x: str, y: str) -> bool:
    # is one of classes x and y derived from the other or from a class that has a common derived
    # class with the other (ClassInfo.overlaps: dispatch on an object of x that isinstance() found
    # to be of such a base reads it as each class derived from that base); every class derives
    # from object
    if x in self.classes and (y == "object" or self.derives(x, y)):
        return True
    if y in self.classes and (x == "object" or self.derives(y, x)):
        return True
    if x in self.classes and y in self.classes:
        for z in self.classes[x].overlaps:
            if self.derives(y, z):
                return True
        for z in self.classes[y].overlaps:
            if self.derives(x, z):
                return True
    return False


def receiver(f: str) -> str:
    # the receiver type of a bound method's type f (fn[m:C.name], fn[d:name:C]), env for a
    # closure's (fn[c:...]), else ""
    if f.startswith("fn[m:") and "." in f:
        return f[5 : f.rfind(".")]  # (a nested class's name holds dots, a method's none: fn[m:Outer.Inner.f])
    if f.startswith("fn[d:") and f.endswith("]"):
        return f[f.rfind(":") + 1 : -1]
    return "env" if f.startswith("fn[c:") else ""


def value_view(self, d: str, u: str, rt_result: bool, rt_operand: bool) -> str:
    # The view of specs.TYPE_VIEWS by which an operand of type u reads a value whose definition
    # gives it type d, or "" for none; value_types decides the machine and bits views, which
    # depend on addresses. rt_result: an rt op defines the value; rt_operand: one reads it
    generic = rt_result or rt_operand
    view = type_view(self, d, u, generic, "")
    if view != "":
        return view
    if (d == "int" and u.startswith("*") and type_view(self, u[1:], "int", generic, "") != "") or (u == "int" and d.startswith("*") and type_view(self, d[1:], "int", generic, "") != ""):
        return "int slot"
    if (rt_result and d == "bool" and u == "int") or (rt_operand and d == "int" and u == "bool"):
        return "runtime bool"
    x = receiver(d)
    y = receiver(u)
    if (x != "" and type_view(self, x, unopt(u), generic, "") != "") or (y != "" and type_view(self, unopt(d), y, generic, "") != ""):
        return "method"
    return ""


def optional_reads(self, fn: IFn, types: dict[str, str], makers: dict[str, str]) -> dict[str, dict[str, bool]]:
    # The values of fn that an operand reads at a type without None where their definition gives
    # them opt[U] of a reference U (the optional view that narrows, specs.TYPE_VIEWS), with the
    # types those operands read them at: the closed-union proof must show each such value not
    # None where an operand reads it so (UnionProof.check_some)
    found: dict[str, dict[str, bool]] = {}
    for b in fn.blocks:
        for i in b.code:
            for a in i.a:
                d = types.get(a.v, "")
                if is_opt(d) and narrows_none(self, d, a.t, makers[a.v] == "rt", i.op == "rt"):
                    if a.v not in found:
                        found[a.v] = {}
                    found[a.v][a.t] = True
    return found


def class_reads(self, fn: IFn, types: dict[str, str]) -> dict[str, dict[str, bool]]:
    # The values of fn that an operand reads at a class that their definition's class does not
    # derive from (the class view that narrows, specs.TYPE_VIEWS: a derived class, or a class
    # that may share an object with it), with the classes they are read at; and a member cast's
    # value, which only code that a test of the object's class leads to reads (CAST_KINDS), at
    # its class wherever it is read. ClassProof must show the object's class derived from each
    members: dict[str, str] = {}
    for b in fn.blocks:
        for i in b.code:
            if i.op == "cast" and i.s == "member" and len(i.r) == 1:
                members[tmpname(i.r[0])] = i.t
    found: dict[str, dict[str, bool]] = {}
    for b in fn.blocks:
        for i in b.code:
            if i.op == "ptr.cmp":
                continue  # (it compares identities, or tests for None, which no class changes)
            for a in i.a:
                d = types.get(a.v, "")
                if a.v in members or (d != "" and d != a.t and narrows_class(self, d, a.t)):
                    if a.v not in found:
                        found[a.v] = {}
                    found[a.v][members[a.v] if a.v in members else a.t] = True
    return found


def union_reads(self, fn: IFn, types: dict[str, str]) -> dict[str, dict[str, bool]]:
    # The values of a closed union that an operand reads at a union without some member of
    # theirs (the class view's "closed union read as one with a common member" that narrows),
    # with the types they are read at: the union proof must show the box holds none of those
    found: dict[str, dict[str, bool]] = {}
    for b in fn.blocks:
        for i in b.code:
            for a in i.a:
                d = types.get(a.v, "")
                if d != "" and d != a.t and narrows_union(self, d, a.t):
                    if a.v not in found:
                        found[a.v] = {}
                    found[a.v][a.t] = True
    return found


def narrows_union(self, d: str, u: str) -> bool:
    # does a union u lack a member of union d: one that is neither among u's members nor a class
    # derived from one of them
    x = unopt(d)
    y = unopt(u)
    if not is_union(x) or not is_union(y):
        return False
    ys = umembers(y)
    for m in umembers(x):
        if m not in ys and not (m in self.classes and len([c for c in ys if c in self.classes and self.derives(m, c)]) > 0):
            return True
    return False


def narrows_class(self, d: str, u: str) -> bool:
    # does an operand of class u read a value of type d, an object (or None) of a class that the
    # class view relates to u (related) but that need not derive from u. (The view rejects a
    # reading of an unrelated class itself)
    x = unopt(d)
    y = unopt(u)
    return x != y and y in self.classes and (x in self.classes or x == "object") and related(self, x, y) and not self.derives(x, y)


def call_table(self, fn: IFn) -> dict[str, dict[str, dict[str, int]]]:
    # each call op's effects in fn, by its op, s and x, which say what it may write and whether
    # it may raise (UnionProof.call_effects, and ClassProof's field facts); tables rather than a
    # string key for each, #1644
    calls: dict[str, dict[str, dict[str, int]]] = {}
    for b in fn.blocks:
        for i in b.code:
            if (i.op == "rt" or i.op == "call" or i.op == "icall" or i.op == "init" or i.op == "gen.resume"):
                if i.op not in calls:
                    calls[i.op] = {}
                if i.s not in calls[i.op]:
                    calls[i.op][i.s] = {}
                calls[i.op][i.s][i.x] = self.opfx(i, fn.fa)
    return calls


def class_members(self, fn: IFn, types: dict[str, str], reads: dict[str, dict[str, bool]]) -> dict[str, list[str]]:
    # for each class that fn's values, slots and class reads name, the classes that may have
    # objects (not those bad_class excluded) and derive from it, sorted: ClassProof's domains
    names: dict[str, bool] = {}
    for t in list(types.values()) + [i.t for i in fn.slots] + [t for v in reads for t in reads[v]]:
        c = unopt(t)
        if is_union(c):
            for m in umembers(c):
                if m in self.classes:
                    names[m] = True
        elif c in self.classes:
            names[c] = True
    out: dict[str, list[str]] = {}
    for c in names:
        out[c] = sorted([x for x in self.classes if not self.classes[x].excluded and self.classes[x].bad == "" and self.derives(x, c)])
    return out


def narrows_none(self, d: str, u: str, rt_result: bool, rt_operand: bool) -> bool:
    # does an operand of type u read a value of type d, an opt[U], at a type that holds no None
    # (U, or a type that a view reads U as), so that the read needs a proof that it is not None
    return u != "None" and not is_opt(u) and lt(u) == "ptr" and value_view(self, d, u, rt_result, rt_operand) == "optional"


def related_reads(self, a: str, b: str) -> bool:
    # may two operands read one value, whose definition gives it only a machine type, a runtime
    # type variable or a placeholder, as types a and b: by a view between them
    x = unopt(a)
    y = unopt(b)
    return x == y or type_view(self, a, b, False, "") != "" or type_view(self, b, a, False, "") != ""


def class_union(self, t: str) -> bool:
    # is t a closed union of classes (union_members), whose box holds an object of one of them
    ms = union_members(t, self.classes)
    return len(ms) > 0 and all(m in self.classes for m in ms)


def call_error(i: Ins, c: IFn) -> str:
    # Why call op i does not have the type of c, the compiled function it calls, or "": as an
    # MLIR func.call has its callee's function type, it passes the parameters that are not typed
    # None (IFn.ps) at their types, then, under the identity ABI, a dyn for each that may hold a
    # number's identity and the &dyn of the result's (calls.py, as gen_lower declares them), and
    # has the callee's return type. A template's empty result whose type each call decides
    # (Gen.typed_empty) is the container of that kind that its caller decided, and a call cycle's
    # call built before its callee's return was decided (Gen.adopt) reads it at the placeholder
    # of that kind its own open result keeps.
    # (no list of the operand types: the verifier runs after each pass, also under GC stress)
    f = c.f
    ids = identity_abi(f)
    n = len(c.ps)
    if ids:
        for j in c.ps:
            if numeric_identity(f.ptypes[j]):
                n += 1
        if numeric_identity(f.ret):
            n += 1
    if len(i.a) != n:
        return f"a call of {i.s} passes {len(i.a)} operands, where it takes {n}"
    k = 0
    for j in c.ps:
        if i.a[k].t != f.ptypes[j]:
            return f"a call of {i.s} passes operand {k} as {i.a[k].t}, where it takes {f.ptypes[j]}"
        k += 1
    for j in c.ps if ids else []:
        if numeric_identity(f.ptypes[j]):
            if i.a[k].t != "dyn":
                return f"a call of {i.s} passes operand {k} as {i.a[k].t}, where it takes dyn"
            k += 1
    if ids and numeric_identity(f.ret) and i.a[k].t != "&dyn":
        return f"a call of {i.s} passes operand {k} as {i.a[k].t}, where it takes &dyn"
    if i.t != f.ret and not (("?" in f.ret or "?" in i.t) and same_kind(f.ret, i.t)):
        return f"a call of {i.s} has type {i.t}, where it returns {f.ret}"
    return ""


def union_word(t: str, e: str) -> bool:
    # is a word packed from a value of type t a word of union e (or an optional union), which a
    # consumer unpacks as e: t is e, or a union of fewer of e's members, which has the same box,
    # optional only where e is
    if t == e:
        return True
    u = unopt(t)
    return is_union(u) and len([m for m in umembers(u) if m not in umembers(unopt(e))]) == 0 and (not is_opt(t) or is_opt(e))


def gen_value_error(self, i: Ins, defs: dict[str, Ins]) -> str:
    # Why gen.value i reads no finished generator's returned value as the type it gives it, or "":
    # its operand is the address of the word GENRET of a handle's promise (a mach.addr of a
    # gen.promise of a generator or a coroutine), its type an int or a packed slot *R, and R the
    # result type of what made the handle where the function shows it: a coroutine's type
    # coro[Y,S,R], or a call of a compiled generator function (its FnInfo.gret). Elsewhere (a
    # generator from a parameter, a container or a field) R is the frontend's word
    # (docs/typed-ir.md#what-the-check-trusts). That the generator has finished, as a test of its
    # state shows before the read, is the op's contract, which no type states
    r = "int" if i.t == "int" else i.t[1:] if i.t.startswith("*") else ""
    if r == "":
        return f"gen.value gives {i.t}: a promise's word holds an int or a packed slot *T"
    a = defs[i.a[0].v] if i.a[0].v in defs else None
    p = defs[a.a[0].v] if a is not None and a.op == "mach.addr" and len(a.a) == 2 and a.a[0].v in defs else None
    if a is None or p is None or a.a[1].v != str(GENRET) or p.op != "gen.promise" or len(p.a) != 1 or not is_handle(p.a[0].t):
        return f"gen.value reads {i.a[0].v}, which is no address of a generator's returned value (word {GENRET} of a handle's gen.promise)"
    h = p.a[0]
    want = ""
    if is_coro(h.t):
        want = cret(h.t)
    else:
        d = defs[h.v] if h.v in defs else None
        if d is not None and d.op == "call" and d.s in self.fll:
            want = self.fns[self.fll[d.s]].f.gret
    if want != "" and want != r:
        return f"gen.value reads what {h.v} returned as {r}, which returns {want}"
    return ""


def slot_of(self, t: str) -> str:
    # the type of the packed slot that to_slot makes of a value of type t: a promoting int's, or a
    # tuple's promoting ints', 64-bit ints (bigints: the same slot), and of t | None t's where None
    # is null (none_null: the same pointer)
    if t == BIG:
        return "int"
    if t == BIGOPT:
        return "opt[int]"
    if BIG in t and is_tuple(unopt(t)):
        t = t.replace(BIG, "int")
    if is_opt(t) and self.none_null(unopt(t)):
        return unopt(t)
    return t


def gen_ret_error(self, fn: IFn, i: Ins, defs: dict[str, Ins]) -> str:
    # Why gen.ret i returns no value of the result type of its function fn (FnInfo.gret, the
    # header's gret), or "": its value's slot is the int of an int result (a promoting int's low
    # word too) or the slot.pack *R of a value of the result type R, which a gen.value of a handle
    # that fn makes reads as R (gen_value_error), so that the promise's word holds only R. A
    # constant (an int, null) or a phi of slots is left to the types of its own definitions
    r = fn.f.gret
    if r == "" or len(i.a) == 0:
        return ""
    d = defs[i.a[0].v] if i.a[0].v in defs else None
    if d is None:
        return ""
    if d.op == "slot.pack":
        got = d.t[1:] if d.t.startswith("*") else d.t
        if slot_of(self, got) != slot_of(self, r):
            return f"gen.ret returns a slot of {got}, where {fn.f.ll} returns {r}"
    elif d.t == "int" and r != "int" and r != BIG:
        return f"gen.ret returns an int, where {fn.f.ll} returns {r}"
    return ""


def yield_word_error(fn: IFn, i: Ins, defs: dict[str, Ins]) -> str:
    # Why gen.yield i, in generator fn whose element type is a union (or an optional union), yields
    # a word that is no word of that union, or "": its consumer unpacks the word that the promise
    # holds as the union (gen_slots). Such a word is a slot.pack of a value of the union, or of a
    # union of fewer of its members, null where the union has None, the first word of the promise
    # of a generator whose element type is such a union (yield from), or a phi or select of such
    # words. A word of a member's payload, or a literal, is no box of the union
    e = gelem(fn.f.ret)
    if len(i.a) == 0:
        return ""
    seen: dict[str, bool] = {}
    work = [i.a[0].v]
    while len(work) > 0:
        v = work.pop()
        if v in seen:
            continue
        seen[v] = True
        d = defs[v] if v in defs else None
        if v == "null" and is_opt(e):
            continue
        if d is not None and d.op == "slot.pack" and len(d.a) == 1 and union_word(d.a[0].t, e):
            continue
        if d is not None and d.op == "mach.load" and len(d.a) == 1 and d.a[0].v in defs:
            p = defs[d.a[0].v]
            if p.op == "gen.promise" and len(p.a) == 1 and is_gen(p.a[0].t) and union_word(gelem(p.a[0].t), e):
                continue
        if d is not None and d.op == "phi":
            work.extend([a.v for a in d.a])
            continue
        if d is not None and d.op == "select" and len(d.a) == 3:
            work.extend([d.a[1].v, d.a[2].v])
            continue
        return f"gen.yield yields {i.a[0].v}, which is no word of the generator's {e}"
    return ""


def own_slots(fn: IFn) -> dict[str, bool]:
    # the registers of fn's slots, each its frame's own memory (not a stack tuple's, k 2: a value)
    own: dict[str, bool] = {}
    for i in fn.slots:
        if i.k != 2:
            own[slot_register(i)] = True
    return own


def identity_buffer_error(i: Ins, c: IFn, own: dict[str, bool]) -> str:
    # Why call op i of c, a compiled function that stores its numeric result's identity box
    # through %idret (gen_ret_), does not pass one of its caller's slots there (own: own_slots), or
    # "": c's store then writes no memory but that slot, which the effect wB says (specs.FX), so
    # that the proofs keep what they know of cells, fields and globals across the call
    if not identity_abi(c.f) or not numeric_identity(c.f.ret) or len(i.a) == 0:
        return ""
    if i.a[-1].v not in own:
        return f"a call of {i.s} passes {i.a[-1].v} as its result's identity buffer, which is no slot of the calling function (wB)"
    return ""


def cast_error(self, fn: IFn, i: Ins, objects: dict[str, bool], types: dict[str, str]) -> str:
    # What the rule of cast i's kind (specs.CAST_KINDS) says of its operand and its result, or "".
    # Every kind keeps the operand's LLVM type, since lowering erases the cast and its uses read
    # the operand (IRModule.erase_casts). A rule holds of the value the operand reads, of the type its
    # definition gives it (types: ir.value_definitions), which the operand reads at that type: a
    # view would read any reference as a %ptr, any packed slot as a %slot, and an object cast's
    # union as another with a common member (specs.TYPE_VIEWS). (A constant or a symbol has no
    # definition; an opaque cast's reference may be read by a view.) objects: the values of the
    # function's object casts
    v = i.a[0].v
    a = i.a[0].t
    t = i.t
    if i.s not in CAST_KINDS:
        return f"cast {i.s or 'of no kind'}, where a cast is of a kind of specs.CAST_KINDS"
    if lt(a) != lt(t) or a == t:
        return f"cast {i.s} of a {a} to a {t}, where a cast reads its operand at another type of its LLVM type"
    if i.s != "opaque" and i.s != "raw" and v in types and types[v] != a:
        return f"cast {i.s} of {v}, a {types[v]} read as a {a}, where a cast of kind {i.s} reads {CAST_KINDS[i.s]}"
    ok = False
    if i.s == "bits":
        ok = (a == "%ptr" and (ref_type(t) or (t.startswith("&") and native_type(t[1:], self.classes)))) or (a == "%slot" and (t == "int" or (t.startswith("*") and native_type(t[1:], self.classes))))
    elif i.s == "object":
        ok = a == "%ptr" and class_union(self, t)
    elif i.s == "member":
        ok = i.a[0].v in objects and t in self.classes and len([m for m in umembers(a) if t == m or self.derives(t, m)]) > 0
    elif i.s == "raw":
        ok = self.rtmode and ref_type(a) and ref_type(t) and (a == RTPTR or t == RTPTR)
    else:
        ok = fn.f.mod == "_pystachy_copy" and ref_type(a) and ref_type(t) and (a == "str" or t == "str")
    return "" if ok else f"cast {i.s} of a {a} to a {t}, where a cast of kind {i.s} reads {CAST_KINDS[i.s]}"


def value_types(self, fn: IFn, types: dict[str, str] | None = None, makers: dict[str, str] | None = None) -> None:
    # Each operand reads its value at the type the value's definition gives it (ir.value_definitions),
    # or by a view of specs.TYPE_VIEWS, as an MLIR operand has its value's one type. An address
    # has a type &T and a packed slot a type *T, and no view reads one as the other.
    if types is None or makers is None:
        types = {}
        makers = {}
        value_definitions(fn, types, makers)
    # (the values whose definition gives them only a machine type, a runtime type variable or a
    # placeholder; the first type an operand of an op but rt reads each at, and where; and the
    # views decided so far, as many operands read alike)
    loose: dict[str, bool] = {}
    for v in types:
        d = types[v]
        if d == "%ptr" or d == "%slot" or "?" in d or NONEVAR in d or rt_generic(d):
            loose[v] = True
    read: dict[str, str] = {}
    firstop: dict[str, str] = {}
    firstat: dict[str, int] = {}
    # (decided by the types, without a string made for each operand, #1644: a view's, by d and
    # u, two bits for each of the four ways rt ops make or read the value, known and found; and
    # whether two operands may read one loose value at a and b)
    views: dict[str, dict[str, int]] = {}
    pairs: dict[str, dict[str, bool]] = {}
    for b in fn.blocks:
        for i in b.code:
            for j in range(len(i.a)):
                v = i.a[j].v
                if v not in types:
                    continue
                d = types[v]
                u = i.a[j].t
                if d == u and v not in loose:
                    continue
                if d.startswith("&") and u.startswith("*"):
                    self.bad_ir(fn, b, f"{i.op} operand {j} reads the address {v} as a packed slot")
                if d.startswith("*") and u.startswith("&"):
                    self.bad_ir(fn, b, f"{i.op} operand {j} reads {v}, a packed slot, as an address")
                ok = d == u
                rt = v in makers and makers[v] == "rt"
                if ok:
                    pass
                elif u == "%ptr":
                    ok = d.startswith("&") or ref_type(d) or d == "None"
                elif u == "%slot":
                    ok = d.startswith("*") or d == "int"
                elif u == "%addr":
                    ok = d.startswith("&")
                elif d == "%ptr" or d == "%slot":
                    # bits, read by an rt op's operand of a runtime type variable (*T, S), as the
                    # runtime reads the word: Gen.instantiate leaves the variables of the rt ops that
                    # passes add after it (unionslots' boxes, dictfuse's lookups). Any other op reads
                    # a machine word, an rt op's result too (its RUNTIME result type), through a bits
                    # cast (Gen.settle)
                    ok = i.op == "rt" and rt_generic(u) and ((u.startswith("&") or ref_type(u)) if d == "%ptr" else (u == "int" or u.startswith("*") or u == "bool"))
                elif "?" in d or "?" in u:
                    # (an empty container's placeholder has the type the frontend decided for it,
                    # Gen.settle, and no use reads it at another: only a runtime signature's
                    # variable reads one that nothing decided, as a template's empty result is,
                    # Gen.typed_empty. A None is read as a first None's opt[None], the type of a
                    # location that only None reached)
                    ok = "?" in d and i.op == "rt" and rt_generic(u)
                elif NONEVAR in d and NONEVAR not in u:
                    # (and a location that only None reached, a first None that nothing gave another
                    # value, is read as such, or by a runtime signature's variable)
                    ok = i.op == "rt" and rt_generic(u)
                else:
                    if d not in views:
                        views[d] = {}
                    seen = views[d].get(u, 0)
                    known = 1 << (2 * ((2 if rt else 0) + (1 if i.op == "rt" else 0)))
                    if seen & known == 0:
                        seen = seen | known | ((known << 1) if value_view(self, d, u, rt, i.op == "rt") != "" else 0)
                        views[d][u] = seen
                    ok = seen & (known << 1) != 0
                if not ok:
                    self.bad_ir(fn, b, f"{i.op} operand {j} reads {v} as {u}, but it is {d}")
                if v in loose and i.op != "rt" and not u.startswith("%") and "?" not in u and NONEVAR not in u:
                    if v not in read:
                        read[v] = u
                        firstop[v] = i.op
                        firstat[v] = j
                    elif read[v] != u:
                        if read[v] not in pairs:
                            pairs[read[v]] = {}
                        if u not in pairs[read[v]]:
                            pairs[read[v]][u] = related_reads(self, read[v], u)
                        if not pairs[read[v]][u]:
                            self.bad_ir(fn, b, f"{i.op} operand {j} reads {v} as {u}, where {firstop[v]} operand {firstat[v]} reads it as {read[v]}")


def loop_label(lp: Loop, x: int) -> str:
    # label x of loop record lp: its head, body, step, exit and then its tests
    if x == 0:
        return lp.head
    if x == 1:
        return lp.body
    if x == 2:
        return lp.step
    if x == 3:
        return lp.exit
    return lp.tests[x - 4]


def check_structure(self, fn: IFn, at: dict[str, int]) -> Structure:
    # fn's control flow is structured (structure.py): reducible, so that each cycle has one entry,
    # which dominates it. Each loop record names blocks of fn, and where its head is the head of a
    # loop of the flow, its body, step and tests are blocks of that loop and its exit is not. (A
    # record's head may be no loop's head, where every path through its body leaves the loop, and
    # its exit may be reached around it, from a test before the loop: neither is an error.)
    s = Structure(fn, at)
    for e in s.irreducible():
        head = fn.blocks[e[1]].label
        self.bad_ir(fn, fn.blocks[e[0]], f"a branch to {head}, which closes a cycle that {head} does not dominate: control flow that is not structured")
    for lp in fn.loops:
        # (each label of the record, without a list of them for each record and pass, #1644)
        for x in range(4 + len(lp.tests)):
            l = loop_label(lp, x)
            if l != "" and l not in at:
                self.bad_ir(fn, fn.blocks[0], f"the loop at {lp.head} names {l}, which is no block of it")
        if lp.head == "" or not s.reached(at[lp.head]):
            continue
        blocks = s.loop(at[lp.head])
        if len(blocks) == 0:
            continue
        for x in range(1, 3 + len(lp.tests)):
            l = loop_label(lp, x) if x < 3 else lp.tests[x - 3]
            if l != "" and s.reached(at[l]) and at[l] not in blocks:
                self.bad_ir(fn, fn.blocks[at[lp.head]], f"the loop at {lp.head} names {l}, which is not one of its blocks")
        if lp.exit != "" and at[lp.exit] in blocks:
            self.bad_ir(fn, fn.blocks[at[lp.head]], f"the loop at {lp.head} exits to {lp.exit}, one of its own blocks")
    return s


def invoke(i: Ins) -> bool:
    # a call-like op with a normal and an unwind label, which ends its block
    return len(i.b) == 2 and (i.op == "rt" or i.op == "call" or i.op == "icall" or i.op == "init" or i.op == "gen.resume")


def defined_before(fn: IFn, at: dict[str, int], s: Structure, k: int, d: int, u: int, j: int) -> bool:
    # has op d of block k defined its results before op j of block u (the end of u, where j is its
    # length) on every path from entry: earlier in u, or in a block that dominates u. An invoke's
    # results are first seen at the start of its normal successor, every edge into which, from
    # code entry reaches or not, must come from the invoke's block
    i = fn.blocks[k].code[d]
    if invoke(i):
        n = at[i.b[0]]
        for x in range(s.pfrom[n], s.pfrom[n + 1]):
            if s.preds[x] != k:
                return False
        return s.dominates(n, u)
    return d < j if k == u else s.dominates(k, u)


def check_definitions(self, fn: IFn, at: dict[str, int], s: Structure) -> None:
    # fn is in SSA form, as tools/lean_boundary/PystachyDominance.lean proves of finalized IR: each
    # value (%tN) is the result of one op, each operand that reads one reads a value some op
    # defines and each slot operand names a slot of fn. In code that entry reaches, an op reads a
    # value where its definition has run on every path from entry (defined_before), and a phi
    # reads its operand at the end of the predecessor its label names. (Each value's block and
    # position in two maps keyed by its cached name, rather than a record for each value, #1644)
    where: dict[str, int] = {}
    pos: dict[str, int] = {}
    # Entry registers are named by their full spelling. A slot and its flag may share
    # a number, and a None parameter leaves a gap in the arguments lowering receives.
    entry: dict[str, bool] = {}
    for i in fn.slots:
        v = slot_register(i)
        if v in entry:
            self.bad_ir(fn, fn.blocks[0], f"slot {v} is declared twice")
        entry[v] = True
    ids = identity_abi(fn.f)
    for p in fn.ps:
        entry[param_name(p, False)] = True
        if ids and numeric_identity(fn.f.ptypes[p]):
            entry[param_name(p, True)] = True
    if ids and numeric_identity(fn.f.ret):
        entry["%idret"] = True
    for k in range(len(fn.blocks)):
        b = fn.blocks[k]
        for d in range(len(b.code)):
            for x in b.code[d].r:
                v = tmpname(x)
                if v in where:
                    self.bad_ir(fn, b, f"{b.code[d].op} defines {v}, which an op in {fn.blocks[where[v]].label} defines too")
                where[v] = k
                pos[v] = d
    for u in range(len(fn.blocks)):
        b = fn.blocks[u]
        reached = s.reached(u)
        for j in range(len(b.code)):
            i = b.code[j]
            for x in range(len(i.a)):
                v = i.a[x].v
                if v not in where:
                    kind = operand_kind(v)
                    if kind == OPERAND_VALUE:
                        self.bad_ir(fn, b, f"{i.op} operand {x} reads {v}, which no op defines")
                    if kind == OPERAND_PARAM and v not in entry:
                        self.bad_ir(fn, b, f"{i.op} operand {x} reads the parameter {v}, which the function does not receive")
                    if kind == OPERAND_SLOT and v not in entry:
                        self.bad_ir(fn, b, f"{i.op} operand {x} names the slot {v}, which the function does not hold")
                    continue
                if not reached:
                    continue
                k = where[v]
                if i.op != "phi":
                    if not defined_before(fn, at, s, k, pos[v], u, j):
                        self.bad_ir(fn, b, f"{i.op} operand {x} reads {v}, whose definition in {fn.blocks[k].label} does not run before it on every path")
                elif s.reached(at[i.b[x]]) and not defined_before(fn, at, s, k, pos[v], at[i.b[x]], len(fn.blocks[at[i.b[x]]].code)):
                    self.bad_ir(fn, b, f"phi operand {x} reads {v} from {i.b[x]}, whose definition in {fn.blocks[k].label} does not run before the end of {i.b[x]} on every path")


def verify_dynamic_raw(self, fn: IFn) -> None:
    # Raw dynamic payload bits are only an identity-comparison input: a bits cast reads them as
    # an int, which only a direct integer equality comparison reads. Collect all producers
    # before uses: block order and an operand's annotation cannot hide a reinterpretation or
    # later producer. No phi/slot/call transport is admitted, so another pass cannot launder
    # the bits into a type. (The op's address is a temporary of its lowering, which gen_verify
    # admits as no op's operand.)
    payloads: dict[str, bool] = {}
    words: dict[str, bool] = {}
    for b in fn.blocks:
        for i in b.code:
            if i.op == "dyn.raw":
                payloads[tmpname(i.r[1])] = True
    for b in fn.blocks:
        for i in b.code:
            if i.op == "cast" and i.s == "bits" and i.t == "int" and len(i.a) == 1 and i.a[0].v in payloads:
                words[tmpname(i.r[0])] = True
    for b in fn.blocks:
        for i in b.code:
            for a in i.a:
                if (a.v in payloads and not (i.op == "cast" and i.s == "bits" and i.t == "int")) or (a.v in words and not (i.op == "num.cmp" and (i.s == "==" or i.s == "!=") and a.t == "int")):
                    self.bad_ir(fn, b, "dyn.raw bits require a bits cast to an int that a direct integer equality comparison reads")


def gen_checked(self, fn: IFn, eh: bool, mode: int) -> None:
    # Gen.verify of fn as PYSTACHY_IRCHECK asks for it (mode: diagnostics.ircheck_mode's, which is
    # not IRCHECK_OFF). Where a finding is an error (IRCHECK_ERROR), it is verify's own report. By
    # default (IRCHECK_WARN) a finding, or an exception the verifier raises, is kept for the
    # driver's report once the compilation has its result (diagnostics.check_found, an error or,
    # with PYSTACHY_IRCHECK=warn, a warning) and the compilation goes on as it does unverified:
    # the verifier changes nothing of fn or of the program, so stopping it where it found
    # something leaves both as they were. A function with a finding is not verified again
    if mode == IRCHECK_ERROR:
        self.verify(fn, eh)
    elif check_begin(fn.f.ll):
        try:
            self.verify(fn, eh)
        except CheckFailed as found:
            check_found(fn.f.ll, found.error)
        except Exception as raised:
            check_found(fn.f.ll, "the verifier raised " + type(raised).__name__ + ": " + str(raised))
        finally:
            check_end()


def gen_verify(self, fn: IFn, eh: bool) -> None:
    # The verifier (PYSTACHY_IRCHECK, gen_checked): fn is well formed. Every op is in IROPS, an rt op's key in RUNTIME;
    # call and init ops call compiled
    # functions (or, in runtime mode, runtime.c's functions that runtime.py declares), a call of
    # a compiled function at its type (call_error); every block
    # has a label of its own, the first block's being entry; every block ends with its one
    # terminator; branches go to blocks of fn, and the flow is structured (check_structure); each
    # value has one definition, which runs before each of its reads (check_definitions); a phi
    # starts its block, and its predecessors branch there; each op holds exactly the numbers
    # its lowering prints (Ins.r), and no number or label is above IFn.n. Exceptions (once the
    # passes of eh_ir have run, eh): a landing op is alone in its block, which only the unwind
    # edges of invokes reach, and every invoke's unwind edge goes to one; in a block that a
    # try statement covers, no call that may raise is left a call, nor a raise or throw. In a
    # function the compiler built (IFn.located), every op, a slot too, has its source line
    at: dict[str, int] = {}
    union_types: dict[str, list[str]] = {}
    union_proofs = False
    dynamic_proofs = False
    dynamic_raw = False
    machine_tags = False
    lands: dict[str, bool] = {}
    temps: dict[str, str] = {}  # (each lowering temporary that an op defines, OP_TEMPS: its op)
    objects: dict[str, bool] = {}  # (the values of object casts, which few ops may read: cast_error)
    casts = False
    own = own_slots(fn)  # (the identity buffer a call passes: identity_buffer_error)
    # (the definitions of a union generator's values, whose yields yield words of its union:
    # yield_word_error)
    yields: dict[str, Ins] = {}
    union_gen = is_gen(fn.f.ret) and is_union(unopt(gelem(fn.f.ret)))
    # (and of a function's values where it reads a generator's returned value, gen_value_error,
    # or returns one of its own, gen_ret_error)
    values = len([i for b in fn.blocks for i in b.code if i.op == "gen.value" or (i.op == "gen.ret" and len(i.a) > 0)]) > 0
    if union_gen or values:
        for b in fn.blocks:
            for i in b.code:
                for x in i.r:
                    yields[tmpname(x)] = i
    for b in fn.blocks:
        if len(b.code) > 0 and b.code[0].op == "landing":
            lands[b.label] = True
        for i in b.code:
            if i.op in OP_TEMPS:
                for j in OP_TEMPS[i.op]:
                    if j < len(i.r):
                        temps[tmpname(i.r[j])] = i.op
            if i.op == "cast":
                casts = True
                if i.s == "object" and len(i.r) == 1:
                    objects[tmpname(i.r[0])] = True
    # (the type of each value where it is defined, of which a cast's rule holds: cast_error)
    defined: dict[str, str] = {}
    makers: dict[str, str] = {}
    if casts:
        value_definitions(fn, defined, makers)
    for i in fn.slots:
        if i.op != "slot" or len(i.r) != 1:
            self.bad_ir(fn, fn.blocks[0], f"a {i.op} op among the slots, with {len(i.r)} numbers")
        if i.r[0] > fn.n:
            self.bad_ir(fn, fn.blocks[0], f"the slot of {i.s} numbered {i.r[0]}, above IFn.n ({fn.n})")
        shape = op_shape_error(i, True)
        if shape != "":
            self.bad_ir(fn, fn.blocks[0], shape)
        if i.line == 0 and fn.located:
            self.bad_ir(fn, fn.blocks[0], f"slot {slot_register(i)} has no source line")
    for j in range(len(fn.blocks)):
        l = fn.blocks[j].label
        if l == "":
            self.bad_ir(fn, fn.blocks[j], f"block {j} without a label")
        if (j == 0) != (l == "entry"):
            self.bad_ir(fn, fn.blocks[j], "a block named entry that is not the first, or a first that is not entry")
        if l in at:
            self.bad_ir(fn, fn.blocks[j], "a second block of that name")
        if l.startswith("L") and label_above(l, fn.n):
            self.bad_ir(fn, fn.blocks[j], f"a label above IFn.n ({fn.n})")
        at[l] = j
    # (each block's successors, by its position j: labels[sfrom[j]:sfrom[j + 1]], in one list
    # rather than one for each block, #1644)
    labels: list[str] = []
    sfrom: list[int] = [0]
    types = OpTypes(fn, self.classes, union_types)
    merged = merged_blocks(fn, self.source_lines.enabled)
    for b in fn.blocks:
        start = len(labels)
        for j in range(len(b.code)):
            i = b.code[j]
            if i.op not in IROPS:
                self.bad_ir(fn, b, f"unknown op {i.op}")
            # (its row first, its shape and then its types, as MLIR's generated verifiers precede
            # an op's own; the checks of each op below assume both)
            shape = op_shape_error(i, False)
            if shape == "":
                shape = op_type_error(types, i)
            if shape != "":
                self.bad_ir(fn, b, shape)
            if i.line == 0 and fn.located and b.label not in merged:
                self.bad_ir(fn, b, f"{i.op} {i.s} has no source line" if i.s != "" else f"{i.op} has no source line")
            inv = invoke(i)
            if ("T" in IROPS[i.op] or inv) != (j == len(b.code) - 1):
                self.bad_ir(fn, b, f"a terminator in the middle, at {i.op}" if j < len(b.code) - 1 else f"no terminator, last {i.op}")
            if i.op == "landing" and j > 0:
                self.bad_ir(fn, b, "a landing op after other ops")
            if inv and i.b[1] not in lands:
                self.bad_ir(fn, b, f"an invoke whose unwind edge goes to {i.b[1]}, which is no landing block")
            # (an invoke's normal edge, a phi's none, another op's every label: counted rather
            # than sliced, as the verifier reads each op after each pass, #1644)
            for x in range(1 if inv else 0 if i.op == "phi" else len(i.b)):
                if i.b[x] in lands:
                    self.bad_ir(fn, b, f"a branch to the landing block {i.b[x]}, which only unwind edges may reach")
            if eh and b.handler != "" and (i.op == "raise" or i.op == "throw" or (not inv and (i.op == "rt" or i.op == "call" or i.op == "icall" or i.op == "init" or i.op == "gen.resume") and self.opfx(i, fn.fa) & FXBIT["R"] != 0)):
                self.bad_ir(fn, b, f"{i.op} {i.s} may raise, in a block {b.handler} covers, but goes to no landing block")
            if (i.op == "raise" or i.op == "throw") and (i.k < 0 or i.k > 1 or (i.k == 1 and (not fn.coro or b.handler != ""))):
                # (finished: a generator's own landing raises out of it, where no handler covers)
                self.bad_ir(fn, b, f"{i.op} with finished {i.k}, where it is 0, or 1 in a generator outside any handler")
            if i.op == "phi" and j > 0 and b.code[j - 1].op != "phi":
                self.bad_ir(fn, b, "a phi after other ops")
            if i.op == "rt":
                if i.s == "ubox":
                    union_proofs = True
                if i.s not in self.rtfns:
                    self.bad_ir(fn, b, f"no RUNTIME entry for {i.s}" if i.s not in RUNTIME else f"{i.s}, which runtime() did not declare")
                # (its types instantiate its runtime function's signature, Gen.instantiate; a
                # native list read's or write's own contract below is stricter)
                error = rt_instance_error(i, self.rtfns[i.s].sig) if i.s not in LIST_READS and i.s not in LIST_WRITES else ""
                if error != "":
                    self.bad_ir(fn, b, error)
                if i.s in LIST_WRITES:
                    error = list_write_error(i, int_lists(), self.rtfns[i.s].sig)
                    if error != "":
                        self.bad_ir(fn, b, error)
                if i.s in CONTAINER_STORES:
                    # (what another call stores into its receiver, which its instance does not
                    # compare with the receiver's items)
                    error = container_store_error(i, self.rtfns[i.s].sig, self.recursive)
                    if error != "":
                        self.bad_ir(fn, b, error)
            if i.op == "list.store" and (int_lists() or dynamic_program()):
                # an item assignment that listguard proved within the list's length, in a program
                # whose lists hold no numeric identities (none opts in): no index check, and no
                # identity companion to update, which list.set would
                self.bad_ir(fn, b, "list.store in a program whose lists may hold numeric identities")
            if i.op == "list.len" or i.op == "list.load" or (i.op == "rt" and i.s in LIST_READS):
                error = list_read_error(i, self.rtfns[i.s].sig if i.op == "rt" else None)
                if error != "":
                    self.bad_ir(fn, b, error)
            if i.op == "empty.kind":
                if i.k < 0 or i.k >= len(self.holes):
                    self.bad_ir(fn, b, "empty.kind needs a valid type hole")
                t = i.a[0].t
                if i.k == 0 and "?" in t:
                    self.bad_ir(fn, b, "empty.kind needs a dict/set key type or a deferred hole")
                h = self.holes[i.k] if i.k > 0 else t
                if h != "" and (not same_kind(t, h) or "?" in h):
                    self.bad_ir(fn, b, "empty.kind needs a concrete hole of the same dict/set kind")
                if "?" not in t and h != t:
                    # (lowering stores the key kind of the hole's type: that of the container read,
                    # once its type is decided)
                    self.bad_ir(fn, b, f"empty.kind of hole {i.k} reads a {t}, where its hole holds {h or 'no type'}")
            if i.op == "rt" and i.k > 0 and (i.s == "list.new" or i.s == "dict.new" or i.s == "set.new"):
                # A container made empty (Gen.hole) is lowered by its hole's type (Gen.holes), not by
                # its own: its allocator, atomic or scanned, and a dict's or set's key kind. So a
                # decided hole is the op's type, which Gen.decide_hole gives it at once, and an
                # undecided one leaves the type open: a list of strs made with an atomic array would
                # hold pointers that the collector does not scan
                if i.k >= len(self.holes):
                    self.bad_ir(fn, b, f"{i.s} needs a valid type hole")
                h = self.holes[i.k]
                if (h == "" and not placeholder(i.t)) or (h != "" and h != i.t):
                    self.bad_ir(fn, b, f"{i.s} of hole {i.k} has type {i.t}, where its hole holds {h or 'no type'}")
            if i.op == "rt" and (i.s == "list.new_atomic" or i.s == "list.from_const" or i.s == "dict.new_atomic"):
                # (an array that the collector does not scan holds no pointer: a list's items, or a
                # dict's values, are ints, floats or bools, as atomic_list and atomic_dict say)
                if not (atomic_dict(i.t) if i.s == "dict.new_atomic" else atomic_list(i.t)):
                    self.bad_ir(fn, b, f"{i.s} makes a {i.t}, whose array the collector does not scan, where it holds only ints, floats or bools")
            if i.op == "scalar.bin" or i.op == "scalar.cast" or i.op == "scalar.cmp":
                self.verify_scalar(fn, b, i)
            if i.op == "switch":
                # (its cases are distinct int literals, with the default's label and then one for
                # each case; a block that starts with a phi it reaches by one edge at most, as a
                # phi has one entry for each block that branches there)
                cases: dict[str, bool] = {}
                for cv in i.a[1:]:
                    if not (cv.v[1:] if cv.v.startswith("-") else cv.v).isdigit() or cv.v in cases:
                        self.bad_ir(fn, b, "switch needs distinct int literal cases")
                    cases[cv.v] = True
                edges: dict[str, int] = {}
                for l in i.b:
                    edges[l] = edges[l] + 1 if l in edges else 1
                    if edges[l] == 2 and l in at and len(fn.blocks[at[l]].code) > 0 and fn.blocks[at[l]].code[0].op == "phi":
                        self.bad_ir(fn, b, f"a switch reaches {l}, which starts with a phi, by more than one edge")
            if i.op == "mach.load" or i.op == "mach.store" or i.op == "mach.addr":
                if i.op == "mach.load" and i.t == "int":
                    machine_tags = True
                self.verify_memory(fn, b, i, False)
            if (i.op == "alloc.fixed" or i.op == "vtuple.make") and "alloc" not in self.rtfns:
                self.bad_ir(fn, b, f"{i.op} needs the alloc runtime declaration")
            if i.op == "field.addr":
                ci = self.classes[i.a[0].t]
                if i.k < 0 or (i.k >= len(ci.fields) and not holds_index(ci.fflag, i.k) and not holds_index(ci.fbox, i.k)):
                    self.bad_ir(fn, b, "field.addr needs a declared field, assignment flag or identity box index")
                t = ci.ftypes[ci.fields[i.k]] if i.k < len(ci.fields) else "dyn" if holds_index(ci.fbox, i.k) else "bool"
                if not addresses(i.t, t):
                    # (also a field compiled while only None had been given to it, Gen.none_field:
                    # once the program is built, gen_settle_program gives it the type a store gave it)
                    self.bad_ir(fn, b, "field.addr result must address the declared member type")
            if i.op == "tuple.load" or i.op == "tuple.store":
                t = i.a[0].t
                ts = targs(t)
                if i.k < 0 or i.k >= tslots(t):
                    self.bad_ir(fn, b, f"{i.op} needs an in-range item index")
                if i.k >= len(ts) and (i.s != BIG or ts[i.k - len(ts)] != BIG):
                    self.bad_ir(fn, b, f"{i.op} of a slot past the items needs a promoting int item's Mpz word")  # (tslots)
                if i.k < len(ts) and (i.s != ts[i.k] or not native_type(i.s, self.classes)):
                    self.bad_ir(fn, b, f"{i.op} needs the declared native item type")
                # (an item's slot is packed: it holds the item, a promoting int's its 64-bit int; a
                # slot past the items holds an Mpz word, which no type describes; %slot claims none)
                got = i.t if i.op == "tuple.load" else i.a[1].t if len(i.a) == 2 else ""
                if 0 <= i.k < len(ts) and got != "%slot" and got != "*" + packed_item(ts[i.k]):
                    self.bad_ir(fn, b, f"{i.op} of item {i.k} needs *{packed_item(ts[i.k])}, got {got}")
                if i.k >= len(ts) and got != "%slot":
                    self.bad_ir(fn, b, f"{i.op} of an Mpz word needs %slot, got {got}")
            if i.op == "slot.unpack" and len(i.a) == 1 and i.a[0].t != "%slot" and not packed_of(i.a[0].t, i.t):
                self.bad_ir(fn, b, f"slot.unpack of a {i.t} needs *{i.t} or %slot, got {i.a[0].t}")
            if i.op == "slot.pack" and i.t != "%slot" and len(i.a) == 1 and not packed_of(i.t, i.a[0].t):
                self.bad_ir(fn, b, f"slot.pack of a {i.a[0].t} needs *{i.a[0].t} or %slot, got {i.t}")
            if i.op == "cast" and len(i.a) == 1:
                error = cast_error(self, fn, i, objects, defined)
                if error != "":
                    self.bad_ir(fn, b, error)
            if i.op == "num.cast" and i.a[0].t != "bool" and not (i.a[0].t == "int" and i.t == "float"):
                self.bad_ir(fn, b, "num.cast needs bool to int/float or int to float")
            if i.op == "num.cmp" and i.s not in ICMP:
                self.bad_ir(fn, b, "num.cmp needs a source comparison: ==, !=, <, <=, > or >=")
            if i.op == "int.ucmp" and i.s not in ["<", "<=", ">", ">="]:
                self.bad_ir(fn, b, "int.ucmp needs an unsigned order comparison: <, <=, > or >=")
            if i.op == "ptr.cmp" and i.s != "==" and i.s != "!=":
                self.bad_ir(fn, b, "ptr.cmp needs == or !=")
            if i.op == "union.tag" or i.op == "union.payload" or i.op == "union.raw":
                # (its operand's members, which its types validated: OpTypes.unions)
                union_proofs = True
                if i.op == "union.payload" and i.s not in union_types[i.a[0].t]:
                    self.bad_ir(fn, b, f"union.payload of {i.s or 'no member'}, which {i.a[0].t} does not hold")
                if i.op == "union.payload" and i.t != "%slot" and not packed_of(i.t, i.s):
                    self.bad_ir(fn, b, f"union.payload of {i.s} needs the packed slot *{i.s}, got {i.t}")
            if i.op == "dyn.payload":
                dynamic_proofs = True
                if i.s == "" or i.s == "dyn" or i.s.startswith("%"):
                    self.bad_ir(fn, b, "dyn.payload needs the type of the payload it reads")
                if i.t != "%slot" and not packed_of(i.t, i.s):
                    self.bad_ir(fn, b, f"dyn.payload of {i.s} needs the packed slot *{i.s}, got {i.t}")
            if i.op == "dyn.raw":
                dynamic_raw = True
                if len(i.r) != 2 or i.r[0] < 0 or i.r[1] < 0 or i.r[0] == i.r[1]:
                    self.bad_ir(fn, b, "dyn.raw needs two distinct nonnegative result numbers")
            if i.op.startswith("gen."):
                self.verify_gen(fn, b, i, j)
            for a in i.a:
                if operand_kind(a.v) < 0:
                    self.bad_ir(fn, b, f"{i.op} operand {a.v} is no value, parameter, slot, symbol or constant")
                if a.v in temps:
                    self.bad_ir(fn, b, f"{i.op} operand {a.v} is a temporary of a {temps[a.v]} op's lowering, which no op may use")
                if a.v in objects and not (i.op == "ptr.cmp" or (i.op == "mach.load" and a.t == "%ptr" and (i.t == "int" or i.t == "%ptr")) or (i.op == "cast" and i.s == "member")):
                    self.bad_ir(fn, b, f"{i.op} reads {a.v}, an object cast's value, which only a ptr.cmp, a mach.load of its class word (an int or a %ptr) or a member cast reads")
            n = self.nums(i)
            if len(i.r) != n:
                self.bad_ir(fn, b, f"{i.op} {i.s} with {len(i.r)} numbers, where its lowering prints {n}")
            for x in i.r:
                if x > fn.n:
                    self.bad_ir(fn, b, f"{i.op} {i.s} numbered {x}, above IFn.n ({fn.n})")
            if (i.op == "call" and i.s not in self.fll and i.s not in self.externs) or (i.op == "init" and "@init." + i.s not in self.fll):
                self.bad_ir(fn, b, f"a call of {i.s}, which is not compiled")
            if i.op == "call" and i.s in self.fll:
                error = call_error(i, self.fns[self.fll[i.s]])
                if error == "":
                    error = identity_buffer_error(i, self.fns[self.fll[i.s]], own)
                if error != "":
                    self.bad_ir(fn, b, error)
            if i.op == "gen.yield" and union_gen:
                error = yield_word_error(fn, i, yields)
                if error != "":
                    self.bad_ir(fn, b, error)
            if i.op == "gen.value":
                error = gen_value_error(self, i, yields)
                if error != "":
                    self.bad_ir(fn, b, error)
            if i.op == "gen.ret":
                error = gen_ret_error(self, fn, i, yields)
                if error != "":
                    self.bad_ir(fn, b, error)
            if i.op != "phi" and len(i.b) > 0:
                labels.extend(i.b)
            if i.op == "check":
                ck = i.x if i.x != "" else i.s
                labels.append(fn.cold[ck] if ck in fn.cold else f"(none for {ck})")
        if len(b.code) == 0:
            self.bad_ir(fn, b, "no terminator")
        for x in range(start, len(labels)):
            if labels[x] not in at or labels[x] == "entry":
                self.bad_ir(fn, b, f"a branch to {labels[x]}, which is no block of it")
        sfrom.append(len(labels))
    for b in fn.blocks:
        for i in b.code:
            if i.op == "phi":
                for l in i.b:
                    if l not in at or not branches_to(labels, sfrom, at[l], b.label):
                        self.bad_ir(fn, b, f"a phi from {l}, which does not branch there")
    check_definitions(self, fn, at, check_structure(self, fn, at))
    if dynamic_raw:
        verify_dynamic_raw(self, fn)
    # (the values each block may still read, which every proof below reads: found once, #1644)
    live: dict[str, LiveAt] | None = None
    # (each call op's effects, which the union and class proofs read: call_table, made once)
    calls: dict[str, dict[str, dict[str, int]]] | None = None
    if dynamic_proofs:
        live = live_values(fn, at)
        dynamic = DynamicProof(fn, DynTypes(self.consts, self.dyntypes, self.dynfnt), live, at)
        if len(dynamic.cells) > 0:
            calls = call_table(self, fn)
            dynamic.calls = calls
        dynamic.run()
        for j in range(len(dynamic.bad)):
            self.bad_ir(fn, fn.blocks[at[dynamic.badblocks[j]]], dynamic.bad[j])
    # Casts, optional reads and operand types use the same immutable definitions.
    # Without casts, wait until structural checks have validated each instruction.
    if not casts:
        value_definitions(fn, defined, makers)
    narrowed = optional_reads(self, fn, defined, makers)
    ureads = union_reads(self, fn, defined)
    unions = union_proofs or (machine_tags and has_machine_union_tag(fn))
    # (each block's successors as a list of their own, for the checks below that read them so)
    succ: list[list[str]] = []
    if unions or len(narrowed) > 0:
        for j in range(len(fn.blocks)):
            succ.append(labels[sfrom[j] : sfrom[j + 1]])
    if not unions and len(narrowed) > 0 and private_optional_reads(fn, narrowed, at, succ):
        narrowed.clear()
    if len(narrowed) > 0 or len(ureads) > 0 or (unions and not simple_union_proof(fn, self.utags, at, succ, union_types, self.classes)):
        calls = call_table(self, fn)
        # (the classes of the objects whose fields fn addresses, each with those that may be the
        # same object: related, ClassInfo.overlaps, or equal; a store to one's field may change
        # another's only so)
        kin: dict[str, dict[str, bool]] = {}
        for b in fn.blocks:
            for i in b.code:
                if i.op == "field.addr" and i.a[0].t not in kin:
                    kin[i.a[0].t] = {}
        for left in kin:
            for right in kin:
                kin[left][right] = left == right or left not in self.classes or right not in self.classes or related(self, left, right)
        if live is None:
            live = live_values(fn, at)
        proof = UnionProof(fn, self.utags, calls, self.gtypes, self.globs, self.tconstdata, narrowed, kin, unions, self.classes, ureads, live, at)
        proof.run()
        for j in range(len(proof.bad)):
            self.bad_ir(fn, fn.blocks[at[proof.badblocks[j]]], proof.bad[j])
    reads = class_reads(self, fn, defined)
    if len(reads) > 0:
        if live is None:
            live = live_values(fn, at)
        if calls is None:
            calls = call_table(self, fn)
        cproof = ClassProof(fn, self.classes, class_members(self, fn, defined, reads), defined, reads, live, at, calls)
        cproof.run()
        for j in range(len(cproof.bad)):
            self.bad_ir(fn, fn.blocks[at[cproof.badblocks[j]]], cproof.bad[j])
    # (after the proofs above, whose findings name what a reading breaks more closely)
    value_types(self, fn, defined, makers)

def gen_verify_gen(self, fn: IFn, b: Blk, i: Ins, j: int) -> None:
    # a generator op (docs/internals.md#generators), past its row's shape and types: gen.start
    # ends the entry block of a generator function (IFn.coro) and names it; gen.yield (cleanup 0
    # or 1) and gen.ret suspend one, with the %ptr of a promoting int after the slot in a program
    # that opts in to them (specs.GENVALP), and in identity-tracking code a scalar or optional
    # numeric gen.yield also with its dyn identity companion (an async generator's items: its
    # awaits have the slot alone); gen.promise without an operand is its own promise
    own = i.op == "gen.start" or i.op == "gen.yield" or i.op == "gen.ret" or (i.op == "gen.promise" and len(i.a) == 0)
    if own and not fn.coro:
        self.bad_ir(fn, b, f"{i.op} outside a generator function")
    if i.k < 0 or i.k > 1:
        # (only gen.yield's row names k, its cleanup: the others' is reported as outside their rows)
        self.bad_ir(fn, b, f"{i.op} with cleanup {i.k}, where it is 0 or 1")
    if i.op == "gen.start" and b is not fn.blocks[0]:
        self.bad_ir(fn, b, "gen.start must end the entry block, with the generator's name and its first block")
    hi = len(i.a) == 2 and int_program()
    companion = fn.coro and (is_gen(fn.f.ret) or fn.f.agen) and generator_identity(gelem(fn.f.ret), self.fn_identity(fn.f))
    pair = len(i.a) == 3 and companion
    if pair and (not int_program() or gelem(fn.f.ret) != "int") and i.a[1].v != "null":
        self.bad_ir(fn, b, "gen.yield without a wide integer needs a null high placeholder")
    # (an async generator's await gives no item: only its slot, whatever its items carry, as the
    # async for that steps it reads the item and its companion only where GENRET says it yielded)
    if i.op == "gen.yield" and ((not pair and not (fn.f.agen and len(i.a) == 1)) if companion else len(i.a) != 1 and not hi):
        self.bad_ir(fn, b, "gen.yield needs the value's slot and the block where it resumes")
    # (so the one-word suspension of an async generator whose items carry more words, an identity
    # companion or a promoting int's pointer, is an await, and an await's slot is the constant 0:
    # an item that lost those words would otherwise pass for one)
    if i.op == "gen.yield" and fn.f.agen and len(i.a) == 1 and (companion or (int_program() and gelem(fn.f.ret) == "int")) and i.a[0].v != "0":
        self.bad_ir(fn, b, f"an async generator's await suspends with the slot 0 alone, and an item with all its words, not slot {i.a[0].v} alone")
    if i.op == "gen.ret" and len(i.a) > 1 and not hi and not (len(i.a) == 3 and promise_identity(fn.f, self.fn_identity(fn.f))):
        self.bad_ir(fn, b, "gen.ret needs the slot of its value, if any, and a number's identity box")
    if i.op == "gen.start" and j != len(b.code) - 1:
        self.bad_ir(fn, b, "gen.start before other ops")

def gen_nums(self, i: Ins) -> int:
    # Runtime and compiled calls depend on their signature; all other counts are
    # fixed by the operation's lowering and need no per-instruction opcode chain.
    if i.op == "rt":
        return 0 if self.rtfns[i.s].sig[0] == "None" else 1
    if i.op == "call" or i.op == "icall":
        return 0 if i.t == "None" else 1
    return RESULT_NUMBERS.get(i.op, 0)

def gen_bad_ir(self, fn: IFn, b: Blk, what: str) -> None:
    fail(f"internal error: bad IR in {fn.f.ll}, block {b.label or '(unnamed)'}: {what}", 0)

def gen_effects(self) -> None:
    # A context is analyzed once regardless of how many call sites use it. Scan local ops
    # and deduplicate dependencies, then reuse/propagate summaries through reverse edges.
    direct: list[int] = []
    calls: list[list[int]] = []
    for fn in self.fns:
        m = 0
        cs: list[int] = []
        seen: dict[int, bool] = {}
        # (a function's entry depth, gen_enter's snapshot, adds no effect of its own: a counted
        # function's entry gets its own (Gen.recursionscope), an uncounted one keeps it only for
        # its handlers' restorations, whose effects count, and the others drop it)
        snap: Ins | None = None
        if fn.rdepth != "" and len(fn.blocks) > 0 and len(fn.blocks[0].code) > 0:
            first = fn.blocks[0].code[0]
            if first.op == "rt" and first.s == "recursion.depth" and len(first.r) == 1 and tmpname(first.r[0]) == fn.rdepth:
                snap = first
        for b in fn.blocks:
            for i in b.code:
                if i is snap:
                    continue
                c = i.s if i.op == "call" else "@init." + i.s if i.op == "init" else ""
                if c in self.fll:
                    ix = self.fll[c]
                    if ix not in seen:
                        seen[ix] = True
                        cs.append(ix)
                else:
                    m |= self.opfx(i, fn.fa)
        direct.append(m & ~FXBIT["N"])
        calls.append(cs)
    self.summaries.update(direct, calls)
    for j in range(len(self.fns)):
        self.fns[j].fx = self.summaries.fx[j]

def gen_opfx(self, i: Ins, fa: dict[str, bool]) -> int:
    # the effects of op i (FX bits) of a function whose field addresses are fa (IFn.fa): a
    # call's and an init's are its callee's summary (IFn.fx: every letter until effects has
    # computed it, and if the callee is not compiled). Memory effects use typed addresses.
    if i.op == "call" or i.op == "init":
        c = i.s if i.op == "call" else "@init." + i.s
        return self.fns[self.fll[c]].fx if c in self.fll else FXALL
    if i.op == "icall":
        return FXALL  # (a Callable's code: any function of its type)
    if i.op == "rt":
        # (an exception, E, may be an object of an exception class, whose __str__ and __repr__ run;
        # a key hashed by its class, H, runs __hash__ and __eq__, and one hashed by identity, P,
        # its __repr__ where a KeyError names it; a recursive alias's edge, R, lets a value nest
        # past the depth guard of the runtime's descriptor walks)
        f = self.rtfns[i.s]
        # (and a dynamic value, A, may hold any of these: dynamic.py; a list, set or dict of ints may
        # hold one whose text is past CPython's limit, in a program whose lists, sets and dicts hold
        # promoting ints: big_digits, bigints.py; and so may a promoting int, J, of a tuple or a box)
        fx = f.fx | (FXBIT["R"] if f.rq and ("R" in i.x or "A" in i.x or "J" in i.x or (big_digits(i.x) and int_lists())) else 0)
        u = "O" in i.x or "H" in i.x or "A" in i.x or ("P" in i.x and fx & FXBIT["R"] != 0) or ("E" in i.x and len(self.xcls) > 0)
        return FXALL if f.q and u else fx
    if i.op == "mem.load" or i.op == "mem.store" or i.op == "mach.load" or i.op == "mach.store":
        st = i.op == "mem.store" or i.op == "mach.store"
        a = i.a[0].v
        if a.startswith("@"):
            return FXBIT["wG"] if st else FXBIT["rG"]
        if a.startswith("%") and "." in a:
            return 0  # a local slot: no address escapes
        if a in fa:
            return FXBIT["wO"] if st else FXBIT["rO"]
        if st and a == "%idret":
            return FXBIT["wB"]  # (its caller's slot: identity_buffer_error)
        return RAWW if st else RAWR
    return self.opfxs[i.op]

# ---- optimizations (OPTS): passes over an IFn, once the program is built and its effect
# summaries computed, that rewrite ops into cheaper ones (docs/typed-ir.md 7.1)
