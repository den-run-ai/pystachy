"""Analysis component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.module import Mod
from src.pystachy_compiler.specs import ABCS, ABCSMORE, CALLS, CTYPES, ERRNO, FUTURE, MODATTRS, MODFUNCS, MODULES, NOREF, PERCENT, RANGE_METHODS, RANGE_TAKERS, TYPING
from src.pystachy_compiler.syntax import NOKIDS, Node, comp_names, has_kind, mentions, mk, names_in, starred_target
from src.pystachy_compiler.utils import int_fits


def numeric_value(n: Node, names: dict[str, bool], blocked: dict[str, bool], own: dict[str, str]) -> bool:
    # A closed scalar expression: nothing can expose a number's object identity or call
    # user code. Names are exclusively numeric parameters/locals; every store is checked
    # by numeric_statement. Unknown syntax is deliberately outside this proof. In a
    # method, own names its receiver ("@") and that object's plain fields ("." + field:
    # their types), which read no code, and the locals that hold one of its bytes or str
    # fields ("#" + name), which only len() and indexes read
    k = n.kind
    if k in ["int", "float", "True", "False"]:
        return True
    if k == "name":
        return n.s in names
    if k == "walrus":
        return n.s in names and numeric_value(n.kids[0], names, blocked, own)
    if k == "attr":
        return len(n.kids) == 1 and n.kids[0].kind == "name" and "@" in own and n.kids[0].s == own["@"] and own.get("." + n.s, "") in ["int", "float", "bool"]
    if k == "index":
        # (an item of a numeric list, numeric_lists: read as a number, without its object)
        return len(n.kids) == 2 and n.kids[0].kind == "name" and (own.get("#" + n.kids[0].s, "") == "bytes" or ("[" + n.kids[0].s) in own) and numeric_value(n.kids[1], names, blocked, own)
    if k == "call":
        if len(n.kids) != 2 or n.kids[0].kind != "name":
            return False
        callee = n.kids[0].s
        if callee == "len" and n.kids[1].kind == "name" and (("#" + n.kids[1].s) in own or ("[" + n.kids[1].s) in own):
            return callee not in names and callee not in blocked
        return callee in ["int", "float", "bool"] and callee not in names and callee not in blocked and numeric_value(n.kids[1], names, blocked, own)
    allowed = (k == "binop" and n.s in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]) or (k == "unary" and n.s in ["+", "-", "~", "not"]) or k == "ifexp" or (k == "boolop" and n.s in ["and", "or"])
    if k == "cmp":
        allowed = all(op in ["==", "!=", "<", "<=", ">", ">="] for op in n.s.split(","))
    return allowed and all(numeric_value(x, names, blocked, own) for x in n.kids)


def numeric_statement(n: Node, names: dict[str, bool], blocked: dict[str, bool], own: dict[str, str], noresult: bool = False, annotations: bool = False) -> bool:
    # A bounded body whose local numbers only feed scalar operations and the existing
    # typed numeric return ABI. No globals, containers, callbacks, closures or Any storage
    # (but, in a method, its receiver's plain fields and locals holding its bytes or str
    # fields: numeric_value's own).
    k = n.kind
    if k in ["pass", "break", "continue"]:
        return True
    if k == "block":
        return all(numeric_statement(x, names, blocked, own, noresult, annotations) for x in n.kids)
    if k == "assign" and len(n.kids) == 2 and n.kids[0].kind == "name" and ("#" + n.kids[0].s) in own:
        v = n.kids[1]
        return v.kind == "attr" and len(v.kids) == 1 and v.kids[0].kind == "name" and v.kids[0].s == own["@"] and own.get("." + v.s, "") == own["#" + n.kids[0].s]
    if (k == "assign" and len(n.kids) == 2) or (k == "annassign" and len(n.kids) == 3):
        t = n.kids[0]
        if t.kind == "name" and own.get("[" + t.s, "") == "local":
            # (a closed list, numeric_lists: bound to a display of numbers)
            v = n.kids[-1]
            return v.kind == "list" and all(numeric_value(x, names, blocked, own) for x in v.kids)
        if k == "assign" and t.kind == "index" and len(t.kids) == 2 and t.kids[0].kind == "name" and own.get("[" + t.kids[0].s, "") == "local":
            return numeric_value(t.kids[1], names, blocked, own) and numeric_value(n.kids[1], names, blocked, own)
    if k == "expr" and len(n.kids) == 1 and n.kids[0].kind == "call" and len(n.kids[0].kids) == 2:
        c = n.kids[0].kids[0]
        if c.kind == "attr" and c.s == "append" and len(c.kids) == 1 and c.kids[0].kind == "name" and own.get("[" + c.kids[0].s, "") == "local":
            return numeric_value(n.kids[0].kids[1], names, blocked, own)
    if noresult and k == "return":
        return len(n.kids) == 0 or (len(n.kids) == 1 and n.kids[0].kind == "None")
    if noresult and k == "expr" and len(n.kids) == 1:
        value = n.kids[0]
        if value.kind == "call" and len(value.kids) > 0 and value.kids[0].kind == "name" and value.kids[0].s == "print":
            # Builtin print consumes scalar values without exposing their objects.
            # Keyword/expanded arguments, shadowed calls and other values fail closed.
            return "print" not in names and "print" not in blocked and all(x.kind == "str" or numeric_value(x, names, blocked, own) for x in value.kids[1:])
    if k in ["return", "expr"]:
        return len(n.kids) == 1 and numeric_value(n.kids[0], names, blocked, own)
    if annotations and k == "annassign":
        ann = n.kids[1]
        parts = [ann]
        valid = True
        while len(parts) > 0:
            a = parts.pop()
            if a.kind == "binop" and a.s == "|":
                parts.extend(a.kids)
            elif a.kind != "name" or a.s not in ["int", "float", "bool"] or a.s in blocked:
                valid = False
        return valid and len(n.kids) == 3 and n.kids[0].kind == "name" and n.kids[0].s in names and numeric_value(n.kids[2], names, blocked, own)
    if k == "assign" and len(n.kids) == 2 and n.kids[0].kind == "tuple" and n.kids[1].kind == "tuple" and len(n.kids[0].kids) == len(n.kids[1].kids):
        # a, b = b, a + b: every item is evaluated before any store, and a store to a
        # numeric local runs no code. numeric_return_names pairs each target with its item
        return all(x.kind == "name" and x.s in names for x in n.kids[0].kids) and all(numeric_value(x, names, blocked, own) for x in n.kids[1].kids)
    if k in ["assign", "augassign"]:
        if len(n.kids) != 2 or n.kids[0].kind != "name" or n.kids[0].s not in names:
            return False
        return (k == "assign" or n.s in ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]) and numeric_value(n.kids[1], names, blocked, own)
    if k in ["if", "while"]:
        return numeric_value(n.kids[0], names, blocked, own) and all(numeric_statement(x, names, blocked, own, noresult, annotations) for x in n.kids[1:])
    if k == "for":
        it = n.kids[1]
        if n.kids[0].kind == "name" and n.kids[0].s in names and it.kind == "name" and ("[" + it.s) in own:
            return all(numeric_statement(x, names, blocked, own, noresult, annotations) for x in n.kids[2:])
        if n.kids[0].kind != "name" or n.kids[0].s not in names or it.kind != "call" or it.kids[0].kind != "name" or it.kids[0].s != "range":
            return False
        return "range" not in names and "range" not in blocked and 2 <= len(it.kids) <= 4 and all(numeric_value(x, names, blocked, own) for x in it.kids[1:]) and all(numeric_statement(x, names, blocked, own, noresult, annotations) for x in n.kids[2:])
    return False


def short_modulus(m: Node) -> bool:
    # an int literal of one 30-bit digit, as most moduli are: x % m is never x itself, which
    # CPython's remainder of ints may be where m has more digits (expressions.mod_identity)
    return m.kind == "int" and m.s.isdigit() and int(m.s) < (1 << 30)


def kept_remainder(n: Node) -> bool:
    # may binop n, x % m, be x itself
    return n.kind == "binop" and n.s == "%" and len(n.kids) == 2 and not short_modulus(n.kids[1])


def numeric_aliases(n: Node, out: dict[str, bool]) -> None:
    # Names whose object (rather than only numeric payload) can be the expression's value.
    if n.kind == "name":
        out[n.s] = True
    elif n.kind == "walrus" or (n.kind == "unary" and n.s == "+") or kept_remainder(n):
        numeric_aliases(n.kids[0], out)
    elif n.kind == "ifexp":
        for k in n.kids[1:]:
            numeric_aliases(k, out)
    elif n.kind == "boolop":
        for k in n.kids:
            numeric_aliases(k, out)
    elif n.kind == "call" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[0].s in ["int", "float"]:
        numeric_aliases(n.kids[1], out)
    elif n.kind == "index":
        out["[]"] = True  # (an item of a list: numeric_lists, which a function may not return)


def numeric_lists(body: list[Node], params: list[str], names: dict[str, bool], own: dict[str, str]) -> None:
    # The function's closed numeric lists, own["[" + name] = "local": locals that each binding
    # binds to a list display (annotated list[int] or list[float], if at all), which leave names.
    # numeric_statement then lets the body append and store numbers to them, loop over them and
    # read their items as numbers: none of their objects can be observed, nor can the lists
    # leave the function, so they keep no identity companion (gen_list_id_kind)
    seen: dict[str, bool] = {}
    other: dict[str, bool] = {}
    pending = list(body)
    while len(pending) > 0:
        st = pending.pop()
        k = st.kind
        bound = (k == "assign" and len(st.kids) == 2) or (k == "annassign" and len(st.kids) == 3)
        if bound and st.kids[0].kind == "name" and st.kids[-1].kind == "list":
            ann = st.kids[1] if k == "annassign" else None
            if ann is None or (ann.kind == "index" and len(ann.kids) == 2 and ann.kids[0].kind == "name" and ann.kids[0].s == "list" and ann.kids[1].kind == "name" and ann.kids[1].s in ["int", "float"]):
                seen[st.kids[0].s] = True
            else:
                other[st.kids[0].s] = True
        else:
            targets(st, other, True)
        if k != "def" and k != "lambda" and k != "class" and k != "subclass":
            pending.extend(st.kids)
    for x in seen:
        if x not in other and x in names and x not in params:
            names.pop(x, False)
            own["[" + x] = "local"


def numeric_return_names(body: list[Node]) -> dict[str, bool]:
    # Backward closure of aliases that may leave a closed numeric function. Arithmetic
    # breaks provenance but for x % m's x; assignments/branches and same-type conversions
    # preserve it.
    pending = list(body)
    stores: list[Node] = []
    out: dict[str, bool] = {}
    while len(pending) > 0:
        n = pending.pop()
        if n.kind == "return" and len(n.kids) > 0:
            numeric_aliases(n.kids[0], out)
        elif n.kind in ["assign", "annassign", "walrus"]:
            stores.append(n)
        if n.kind != "def" and n.kind != "lambda":
            pending.extend(n.kids)
    changed = True
    while changed:
        before = len(out)
        for n in stores:
            if n.kind == "assign" and n.kids[0].kind == "tuple":
                # (a, b = b, a: each target takes its own item's object; any other value of
                # a tuple target is outside the proof, so all of its aliases may leave)
                v = n.kids[-1]
                paired = v.kind == "tuple" and len(v.kids) == len(n.kids[0].kids)
                for j in range(len(n.kids[0].kids)):
                    if n.kids[0].kids[j].kind == "name" and n.kids[0].kids[j].s in out:
                        numeric_aliases(v.kids[j] if paired else v, out)
                continue
            name = n.s if n.kind == "walrus" else n.kids[0].s
            if name in out:
                numeric_aliases(n.kids[0] if n.kind == "walrus" else n.kids[-1], out)
        changed = len(out) != before
    return out


def target_names(t: Node, out: dict[str, bool]) -> None:
    # the names target t binds, into a dict (names_in)
    if t.kind == "name":
        out[t.s] = True
    elif t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        for k in t.kids:
            target_names(k, out)


def walrus_names(e: Node, out: dict[str, bool]) -> None:
    # x := v binds x in the enclosing function, also inside a comprehension or a lambda's
    # defaults (not in its body)
    if e.kind == "walrus":
        out[e.s] = True
    if e.kind == "lambda":
        for p in e.kids[0].kids:
            walrus_names(p.kids[1], out)
    else:
        for k in e.kids:
            walrus_names(k, out)


def walrus_changes(e: Node, out: dict[str, bool]) -> None:
    # walrus_names(), less those that only x := x binds: x is then the value it was
    if e.kind == "walrus" and not (e.kids[0].kind == "name" and e.kids[0].s == e.s):
        out[e.s] = True
    if e.kind == "lambda":
        for p in e.kids[0].kids:
            walrus_changes(p.kids[1], out)
    else:
        for k in e.kids:
            walrus_changes(k, out)


def body_leaves(body: list[Node]) -> bool:
    # does every pass of a loop body that holds no continue end in a break, a return or a raise,
    # so that the loop's test runs once: the body's last statement is one, or an if with an else
    # whose branches both end so
    if len(body) == 0:
        return False
    st = body[-1]
    if st.kind == "break" or st.kind == "return" or st.kind == "raise":
        return True
    return st.kind == "if" and len(st.kids) == 3 and body_leaves(st.kids[1].kids) and body_leaves(st.kids[2].kids)


def literal_truth(e: Node) -> int:
    # 1 or 0 where the syntax of expression e gives its truth, else -1: a literal (True, None, text,
    # a number by its value, with its sign), a display with no items or with some, a lambda or a
    # generator expression, and a not, an and, an or, a conditional or a := of such
    k = e.kind
    if k == "True" or k == "False" or k == "None":
        return 1 if k == "True" else 0
    if k == "str" or k == "bytes":
        return 1 if e.s != "" else 0
    if k == "fstr":
        return 1 if any([c.kind == "str" and c.s != "" for c in e.kids]) else -1  # (a field may be "")
    if k == "int":
        return 1 if e.s.strip("0") != "" else 0  # (its digits: the literal may not fit an int)
    if k == "float" or k == "complex":
        return 1 if float(e.s if k == "float" else e.s[:-1]) != 0.0 else 0  # (1e-999 is 0.0)
    if k == "ellipsis" or k == "lambda" or (k == "listcomp" and e.s == "gen"):
        return 1
    if k == "tuple" or k == "list" or k == "set" or k == "dict":
        if len(e.kids) == 0:
            return 0
        return -1 if any([c.kind == "starred" or c.kind == "dstar" for c in e.kids]) else 1  # (a starred item may add none)
    if k == "unary":
        o = e.kids[0]
        r = literal_truth(o)
        if e.s == "not":
            return r if r < 0 else 1 - r
        signed = o.kind in ["int", "float", "complex", "True", "False"] or (o.kind == "unary" and o.s != "not")
        return r if (e.s == "-" or e.s == "+") and signed else -1
    if k == "walrus":
        return literal_truth(e.kids[0])
    if k == "boolop":
        a = literal_truth(e.kids[0])
        b = literal_truth(e.kids[1])
        if e.s == "and":
            return 0 if a == 0 or b == 0 else 1 if a == 1 and b == 1 else -1
        return 1 if a == 1 or b == 1 else 0 if a == 0 and b == 0 else -1
    if k == "ifexp":
        c = literal_truth(e.kids[0])
        if c >= 0:
            return literal_truth(e.kids[1 if c == 1 else 2])
        a = literal_truth(e.kids[1])
        return a if a == literal_truth(e.kids[2]) else -1
    return -1


def no_items(e: Node) -> bool:
    # is expression e, by its syntax, nothing to loop over: (), [], {}, "", or a choice among such
    k = e.kind
    if k == "walrus":
        return no_items(e.kids[0])
    if k == "boolop" or k == "ifexp":
        t = literal_truth(e.kids[0])
        if k == "ifexp":
            return no_items(e.kids[1 if t == 1 else 2]) if t >= 0 else no_items(e.kids[1]) and no_items(e.kids[2])
        if t >= 0:
            return no_items(e.kids[0 if (t == 0) == (e.s == "and") else 1])  # (the operand that is the value)
        return no_items(e.kids[0]) and no_items(e.kids[1])
    return k in ["tuple", "list", "dict", "str", "bytes"] and literal_truth(e) == 0


def reads_before(e: Node, x: str, unused: bool) -> int:
    # as expression e runs: 1 where it may read variable x before a := of x has run, 2 where a
    # := of x always runs before any read of it, else 0. A := in an operand that may not run
    # (of and, or or a chained comparison, or inside a comprehension) binds nothing for the
    # reads after that operand; a conditional expression binds x where both its arms do. An
    # operand that a literal decides (False and y, y if True else z) runs or does not, as the
    # literal says; a comparison, a call or arithmetic may go either way. A comprehension's
    # clauses run before its element. A lambda's body runs later, and so does a generator
    # expression's past its first iterable: never, where its value is unused, which is where
    # e's is only tested for truth (a while test, a condition, an operand of not or one that
    # decides an and or an or) or is such a value's operand or its display's or comprehension's
    # item
    k = e.kind
    if k == "name":
        return 1 if e.s == x else 0
    if k == "walrus" and e.s == x:
        return 1 if reads_before(e.kids[0], x, False) == 1 else 2
    if k == "ifexp":
        r = reads_before(e.kids[0], x, True)
        t = literal_truth(e.kids[0])
        if r != 0 or t >= 0:
            return r if r != 0 else reads_before(e.kids[1 if t == 1 else 2], x, unused)
        a = reads_before(e.kids[1], x, unused)
        b = reads_before(e.kids[2], x, unused)
        return 1 if a == 1 or b == 1 else 2 if a == 2 and b == 2 else 0
    always = e.kids  # (the operands that always run, in the order they do; then the others)
    maybe: list[Node] = []
    if k == "lambda":
        always = [p.kids[1] for p in e.kids[0].kids]
    elif k == "call":
        # (the function, then the positional arguments, starred ones too, then the keyword ones)
        always = [c for c in e.kids if c.kind != "kw" and c.kind != "dstar"] + [c for c in e.kids if c.kind == "kw" or c.kind == "dstar"]
    elif k == "boolop":
        t = literal_truth(e.kids[0])
        # (its first operand is the value only where it decides: a true one is never an and's)
        r = reads_before(e.kids[0], x, unused or t == (1 if e.s == "and" else 0))
        if r != 0 or (t >= 0 and (t == 0) == (e.s == "and")):
            return r  # (False and y, True or y: y never runs)
        r = reads_before(e.kids[1], x, unused)
        return r if t >= 0 else 1 if r == 1 else 0
    elif k == "cmp":
        always = e.kids[:2]
        maybe = e.kids[2:]
    elif k == "listcomp" or k == "asynccomp":
        names: list[str] = []
        comp_names(e, names)
        r = reads_before(e.kids[2], x, False)  # (its first iterable; the rest reads its own x, if it has one)
        if r != 0 or x in names or no_items(e.kids[2]) or (e.s == "gen" and unused):
            return r
        # one pass of its loops, in the order it runs: the later clauses (a for clause's
        # iterable, a condition), then the element, and none of it after a clause that a
        # literal ends (if False, for i in ()). A := in it binds for the rest of that pass, not
        # after the comprehension, whose loops may run no pass
        for c in e.kids[3:]:
            part = c.kids[1] if c.kind == "compfor" else c.kids[0] if c.kind == "compif" else c
            r = reads_before(part, x, c.kind != "compfor")  # (a condition is only tested for truth)
            if r != 0:
                return 1 if r == 1 else 0
            if (c.kind == "compfor" and no_items(part)) or (c.kind != "compfor" and literal_truth(part) == 0):
                return 0
        return 1 if reads_before(e.kids[0], x, unused) == 1 else 0  # (an unused list's items are unused)
    # do the operands' values stay unused: those of not, and of an unused display or set or
    # dict comprehension (a starred item is looped over: its own node passes that on)
    sub = (k == "unary" and e.s == "not") or (unused and k in ["tuple", "list", "set", "dict", "dictstar", "setcomp", "dictcomp"])
    for c in always:
        r = reads_before(c, x, sub)
        if r != 0:
            return r
    for c in maybe:
        if reads_before(c, x, sub) == 1:
            return 1
    return 0


def genexp_walrus(n: Node, out: dict[str, bool]) -> None:
    # the names that := in the generator expressions of code n assigns (walrus_names): variables
    # of n's function, which a generator made a value (Gen.genexp_value) assigns when it runs. Not
    # those of the defs and lambdas in n, but those of their defaults and decorators, which run
    # where they are; not a class body's, where CPython rejects := in a comprehension
    k = n.kind
    if k == "listcomp" and n.s == "gen":
        walrus_names(n, out)
        return
    if k == "def" or k == "lambda":
        for p in n.kids[0].kids:
            genexp_walrus(p.kids[1], out)
        for x in [n.kids[1]] + n.kids[3:] if k == "def" else []:
            genexp_walrus(x, out)
        return
    if k == "class" or k == "subclass":
        return
    for kid in n.kids:
        genexp_walrus(kid, out)


def genexp_names(n: Node, out: dict[str, bool]) -> None:
    # the names that the generator expressions of code n hold, where genexp_walrus finds those
    # they assign: what one made a value may read when it runs (Gen.genexp_late)
    k = n.kind
    if k == "listcomp" and n.s == "gen":
        pending = [n]
        while len(pending) > 0:
            x = pending.pop()
            if x.kind == "name":
                out[x.s] = True
            pending.extend(x.kids)
        return
    if k == "def" or k == "lambda":
        for p in n.kids[0].kids:
            genexp_names(p.kids[1], out)
        for x in [n.kids[1]] + n.kids[3:] if k == "def" else []:
            genexp_names(x, out)
        return
    if k == "class" or k == "subclass":
        return
    for kid in n.kids:
        genexp_names(kid, out)


def loads_name(n: Node, x: str, skip: Node) -> bool:
    # does code n read variable x outside node skip (a generator expression that assigns x with
    # :=, Gen.genexp_value): its reads in the defs, lambdas and classes in n too, as a closure's
    # may be of n's x. A name an assignment, a for loop or := binds is no read of it, but the
    # target of an augmented assignment and a del are
    if n is skip:
        return False
    k = n.kind
    if k == "name":
        return n.s == x
    if k == "global" or k == "nonlocal":
        return False
    if k == "def" or k == "lambda":
        # Defaults, annotations and decorators run here, even if a parameter
        # hides x in the body. Keep skip for a generator in a default.
        d = n if k == "def" else lambda_def(n)
        if any(loads_name(c, x, skip) for c in d.kids[:2] + d.kids[3:]):
            return True
        local: dict[str, bool] = {}
        decl: dict[str, str] = {}
        for p in d.kids[0].kids:
            local[p.s] = True
        scope_binds(d.kids[2].kids, local, decl)
        if decl.get(x, "") == "global" or (x in local and x not in decl):
            return False
        return loads_name(d.kids[2], x, skip)
    if k == "listcomp" or k == "asynccomp":
        # Only the first iterable runs outside the comprehension's scope.
        names: list[str] = []
        comp_names(n, names)
        if x in names:
            return loads_name(n.kids[2], x, skip)
    if k == "assign":
        return any(target_loads(t, x, skip) for t in n.kids[:-1]) or loads_name(n.kids[-1], x, skip)
    if k == "for" or (k == "annassign" and n.kids[0].kind == "name"):
        return target_loads(n.kids[0], x, skip) or any(loads_name(c, x, skip) for c in n.kids[1:])
    if k == "walrus":
        return loads_name(n.kids[0], x, skip)
    return any(loads_name(c, x, skip) for c in n.kids)


def target_loads(t: Node, x: str, skip: Node) -> bool:
    # does assigning to target t read x (loads_name): in an attribute's object, a subscript or its
    # index, not where it binds a name
    if t.kind == "name":
        return False
    if t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        return any(target_loads(c, x, skip) for c in t.kids)
    return loads_name(t, x, skip)


def walrus_values(e: Node, name: str, out: list[Node]) -> None:
    # the values that the := of name in expression e assign, in the order they run (as
    # walrus_names finds them)
    for k in e.kids if e.kind != "lambda" else [p.kids[1] for p in e.kids[0].kids]:
        walrus_values(k, name, out)
    if e.kind == "walrus" and e.s == name:
        out.append(e.kids[0])


def none_sites(body: list[Node], out: dict[str, list[Node]]) -> None:
    # the statements in body (into blocks, in order, not into the functions and classes it
    # defines) whose own code may assign each name, as Gen.none_values reads them: a name or a
    # tuple or list target's name item, and a := in a kid that is no block
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        names: dict[str, bool] = {}
        for t in st.kids[:-1] if st.kind == "assign" else NOKIDS:
            for x in t.kids if t.kind == "tuple" or t.kind == "list" else [t]:
                if x.kind == "name":
                    names[x.s] = True
        for kid in st.kids:
            if kid.kind != "block" and kid.kind != "except":
                walrus_names(kid, names)
        for nm in names:
            if nm not in out:
                out[nm] = []
            out[nm].append(st)
        for kid in st.kids:
            if kid.kind == "block":
                none_sites(kid.kids, out)
            elif kid.kind == "except":
                none_sites(kid.kids[1].kids, out)


def attr_targets(t: Node, out: list[Node]) -> None:
    # the attribute targets (o.name) of assignment target t: t itself, or items of a tuple or
    # list target (also starred)
    if t.kind == "attr":
        out.append(t)
    elif t.kind == "tuple" or t.kind == "list":
        for x in t.kids:
            attr_targets(x, out)
    elif t.kind == "starred":
        attr_targets(t.kids[0], out)


def attr_values(n: Node, cls: Node, me: str, out: dict[str, list[Node]], owners: dict[str, list[Node]], none: Node) -> None:
    # the values that code n (everywhere in it: its blocks, functions, classes and lambdas)
    # stores to each attribute name (o.name = v, setattr(o, "name", v)): v where it is the whole
    # value, else (unpacking, +=, a for, with or comprehension target) an "omit" node; and into
    # owners, for each, the class statement cls whose method stores it to its first parameter me
    # (self.name = v), else none
    k = n.kind
    pairs: list[Node] = []  # (each target, then its value)
    if k == "assign":
        for t in n.kids[:-1]:
            xs: list[Node] = []
            attr_targets(t, xs)
            for x in xs:
                pairs.append(x)
                pairs.append(n.kids[-1] if x is t else mk("omit", "", n.line, []))
    elif k == "annassign" and n.kids[0].kind == "attr" and len(n.kids) == 3:
        pairs = [n.kids[0], n.kids[2]]
    elif k == "augassign" or k == "for" or k == "compfor" or (k == "withitem" and len(n.kids) == 2):
        ts: list[Node] = []
        attr_targets(n.kids[-1] if k == "withitem" else n.kids[0], ts)
        for x in ts:
            pairs.append(x)
            pairs.append(mk("omit", "", n.line, []))
    elif k == "call" and len(n.kids) == 4 and n.kids[2].kind == "str" and ((n.kids[0].kind == "name" and n.kids[0].s == "setattr") or (n.kids[0].kind == "attr" and n.kids[0].s == "__setattr__")):
        pairs = [mk("attr", n.kids[2].s, n.line, [n.kids[1]]), n.kids[3]]
    for i in range(0, len(pairs), 2):
        x = pairs[i]
        if x.s not in out:
            out[x.s] = []
            owners[x.s] = []
        out[x.s].append(pairs[i + 1])
        owners[x.s].append(cls if me != "" and x.kids[0].kind == "name" and x.kids[0].s == me else none)
    if k == "class":
        for st in n.kids[0].kids:
            if st.kind == "def" and len(st.kids[0].kids) > 0:
                for kid in st.kids:
                    attr_values(kid, n, st.kids[0].kids[0].s, out, owners, none)  # (a method: its self)
            else:
                attr_values(st, none, "", out, owners, none)
        return
    if k == "def" and me != "" and len([p for p in n.kids[0].kids if p.s == me]) > 0:
        cls = none  # (a function in a method whose parameter hides the method's self)
        me = ""
    for kid in n.kids:
        attr_values(kid, cls, me, out, owners, none)


def attr_fills(body: list[Node], name: str, out: list[Node], ann: bool = False) -> None:
    # the assignments to attribute name in body (into blocks, in order, not into the functions
    # and classes it defines): the object and the value of each, in pairs; for an item of a,
    # o.name = e, the item of a display e, else an index node of e (as Gen.none_values has it).
    # ann: o.name: T = e too (a late field's, Gen.field_early)
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        if ann and st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "attr" and st.kids[0].s == name:
            out.append(st.kids[0].kids[0])
            out.append(st.kids[2])
        e = st.kids[-1] if st.kind == "assign" else st
        for t in st.kids[:-1] if st.kind == "assign" else NOKIDS:
            if t.kind == "attr" and t.s == name:
                out.append(t.kids[0])
                out.append(e)
            elif (t.kind == "tuple" or t.kind == "list") and len([x for x in t.kids if x.kind == "starred"]) == 0:
                disp = (e.kind == "tuple" or e.kind == "list") and len(e.kids) == len(t.kids) and len([x for x in e.kids if x.kind == "starred"]) == 0
                for i in range(len(t.kids)):
                    if t.kids[i].kind == "attr" and t.kids[i].s == name:
                        out.append(t.kids[i].kids[0])
                        out.append(e.kids[i] if disp else mk("index", "", e.line, [e, mk("int", str(i), e.line, [])]))
        for kid in st.kids:
            if kid.kind == "block":
                attr_fills(kid.kids, name, out, ann)
            elif kid.kind == "except":
                attr_fills(kid.kids[1].kids, name, out, ann)


def ann_target(body: list[Node], name: str) -> bool:
    # does code body (into blocks, not into the functions and classes it defines) annotate
    # variable name (name: T, name: T = v)
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        if st.kind == "annassign" and st.kids[0].kind == "name" and st.kids[0].s == name:
            return True
        for kid in st.kids:
            if kid.kind == "block" and ann_target(kid.kids, name):
                return True
            if kid.kind == "except" and ann_target(kid.kids[1].kids, name):
                return True
    return False


def none_display(e: Node) -> str:
    # "list" for a display of None items ([None, None], [None] * n, n * [None]) and "dict" for a
    # dict display whose values are all None ({k: None}), which hold only None so far (see
    # Gen.none_container); else ""
    if e.kind == "binop" and e.s == "*":
        a = none_display(e.kids[0])
        b = none_display(e.kids[1])
        return "list" if (a == "list") != (b == "list") and e.kids[0].kind != "dict" and e.kids[1].kind != "dict" else ""
    if e.kind == "list" and len(e.kids) > 0 and len([x for x in e.kids if x.kind != "None"]) == 0:
        return "list"
    if e.kind == "dict" and len(e.kids) > 0 and len([i for i in range(1, len(e.kids), 2) if e.kids[i].kind != "None"]) == 0:
        return "dict"
    return ""


def stmt_walrus(st: Node, out: dict[str, bool]) -> None:
    # the names that the := in statement st's own expressions bind (not in its blocks, nor in the
    # body of the class or function it defines)
    if st.kind == "subclass":
        for x in st.kids[0].kids[1:] + st.kids[1:]:
            walrus_names(x, out)
        return
    for kid in st.kids:
        if kid.kind == "except":
            walrus_names(kid.kids[0], out)
        elif st.kind == "async":
            stmt_walrus(kid, out)
        elif kid.kind != "block":
            walrus_names(kid, out)


def scope_binds(body: list[Node], out: dict[str, bool], decl: dict[str, str]) -> None:
    # the names a function's body binds (not those of the functions and classes in it), and in
    # decl those its global and nonlocal statements declare
    for st in body:
        k = st.kind
        if k == "global" or k == "nonlocal":
            for g in st.kids:
                decl[g.s] = k
        elif k == "def":
            # (with its defaults, annotations and decorators, which run here)
            out[st.s] = True
            for p in st.kids[0].kids:
                walrus_names(p.kids[0], out)
                walrus_names(p.kids[1], out)
            for x in [st.kids[1]] + st.kids[3:]:
                walrus_names(x, out)
        elif k == "class" or k == "subclass":
            # (with its decorators and bases)
            c = st if k == "class" else st.kids[0]
            out[c.s] = True
            for x in c.kids[1:] + (st.kids[1:] if k == "subclass" else []):
                walrus_names(x, out)
        elif k == "typealias":
            out[st.s] = True
        elif k == "import":
            for a in st.kids:
                if a.s != "*":
                    out[a.s] = True
        elif k == "assign" or k == "del":
            for t in st.kids if k == "del" else st.kids[:-1]:
                target_names(t, out)
        elif (k == "annassign" and (st.s == "" or len(st.kids) == 3)) or k == "augassign" or k == "for":
            target_names(st.kids[0], out)
        elif k == "with":
            for it in st.kids[:-1]:
                if len(it.kids) == 2:
                    target_names(it.kids[1], out)
        if k != "def" and k != "class" and k != "subclass":
            for kid in st.kids:
                if kid.kind == "block":
                    scope_binds(kid.kids, out, decl)
                elif kid.kind == "except":
                    if kid.s != "":
                        out[kid.s] = True
                    walrus_names(kid.kids[0], out)
                    scope_binds(kid.kids[1].kids, out, decl)
                elif k == "async":
                    scope_binds([kid], out, decl)
                else:
                    for nm in kid.s.split() if kid.kind == "pattern" else []:
                        out[nm] = True  # (a match statement's captures)
                    walrus_names(kid, out)


def builtin_module(path: str) -> bool:
    root = path[: path.find(".")] if "." in path else path
    return path in MODULES or root in MODULES or path == "collections.abc"


def clean_doc(s: str) -> str:
    # a docstring as CPython 3.13's compiler keeps it (_PyCompile_CleanDoc): tabs expanded (in
    # columns of characters, which UTF-8 continuation bytes do not start), the first line's leading
    # spaces and the indentation that the other lines with text share removed
    out: list[str] = []
    col = 0
    for i in range(len(s)):
        c = s[i]
        if c == "\t":
            out.append(" " * (8 - col % 8))
            col += 8 - col % 8
        else:
            out.append(c)
            col = 0 if c == "\n" or c == "\r" else col if ord(c) & 192 == 128 else col + 1
    lines = "".join(out).split("\n")
    margin = -1
    for ln in lines[1:]:
        k = len(ln) - len(ln.lstrip(" "))
        if k < len(ln) and (margin < 0 or k < margin):
            margin = k
    kept = [lines[0].lstrip(" ")]
    for ln in lines[1:]:
        kept.append(ln[min(margin, len(ln) - len(ln.lstrip(" "))) if margin > 0 else 0 :])
    return "\n".join(kept)


def names_name(n: Node, name: str) -> bool:
    # does code n name name anywhere: reads, binds or declares it, also in the functions and
    # classes it defines (an import's alias of that name too)
    if (n.kind == "name" or n.kind == "alias") and n.s == name:
        return True
    for k in n.kids:
        if names_name(k, name):
            return True
    return False


# the builtins whose call reads a list's items as a tuple's: what each returns or raises is the
# same for both, and none keeps its argument (see only_reads_items; not tuple(), whose tuple
# argument CPython returns itself, nor iter() or reversed(), whose iterators show their sequence's
# type)
READS_ONLY_FNS = ["len", "enumerate", "sorted", "list", "set", "frozenset", "any", "all", "sum", "min", "max", "zip"]


def called_only(n: Node, fn: str) -> bool:
    # does code n use name fn only as the function its calls call, binding it nowhere
    if (n.kind == "def" or n.kind == "class" or n.kind == "walrus" or n.kind == "except" or n.kind == "alias") and n.s == fn:
        return False
    for i in range(len(n.kids)):
        k = n.kids[i]
        if (k.kind == "name" and k.s == fn and not (n.kind == "call" and i == 0)) or not called_only(k, fn):
            return False
    return True


def reads_args(n: Node) -> list[int]:
    # the arguments (kids) of call n of a builtin of READS_ONLY_FNS that it only iterates: each
    # positional one of zip's; the first of enumerate's, sorted's and sum's (a second is a start,
    # which sum may return); the only one of the others' (min(xs, ys) compares xs itself)
    pos = [i for i in range(1, len(n.kids)) if n.kids[i].kind != "kw"]
    if len([i for i in pos if n.kids[i].kind == "starred"]) > 0 or len(pos) == 0 or pos[0] != 1:
        return []
    f = n.kids[0].s
    if f == "zip":
        return pos
    if f == "enumerate" or f == "sorted" or f == "sum" or len(pos) == 1:
        return [1]
    return []


def only_reads_items(n: Node, name: str, fns: list[str]) -> bool:
    # does code n (a function's body) use variable name only to read its items, so that no code
    # can tell a list in it from a tuple or keep it: as the iterable of a for loop or of a
    # comprehension, an argument of a call of fns (builtins, see READS_ONLY_FNS), x in name, and
    # a truth test (if name, while name, not name, a if name else b,
    # assert name, also as an operand of and or or there: reads_test); never indexed (an empty
    # tuple's IndexError says "tuple index"), stored into, rebound, deleted, or read by a
    # function or class it defines
    k = n.kind
    if k == "name":
        return n.s != name
    if k == "def" or k == "lambda" or k == "class" or k == "subclass":
        return not names_name(n, name)
    targets: list[Node] = []
    if k == "assign":
        targets = n.kids[:-1]
    elif k == "augassign" or k == "annassign" or k == "for" or k == "compfor":
        targets = [n.kids[0]]
    elif k == "listcomp":
        targets = [n.kids[1]]
    elif k == "del":
        targets = n.kids
    elif k == "withitem" and len(n.kids) > 1:
        targets = [n.kids[1]]
    for t in targets:
        if names_name(t, name):
            return False
    ok: list[int] = []  # (the kids that may be name itself)
    if k == "for" or k == "compfor":
        ok = [1]
    elif k == "listcomp":
        ok = [2]
    elif k == "while" or k == "if" or k == "ifexp" or k == "assert" or (k == "unary" and n.s == "not"):
        ok = [0]
    elif k == "cmp":
        # (the container of the chain's last membership test: a middle operand is compared again,
        # 0 in xs == [])
        ops = n.s.split(",")
        ok = [len(ops)] if ops[-1] == "in" or ops[-1] == "not in" else []
    elif k == "call" and n.kids[0].kind == "name" and n.kids[0].s in fns:
        ok = reads_args(n)
    tests = k == "while" or k == "if" or k == "ifexp" or k == "assert" or (k == "unary" and n.s == "not")
    for i in range(len(n.kids)):
        x = n.kids[i]
        if i in ok and tests and not reads_test(x, name, fns):
            return False
        if not (i in ok and x.kind == "name" and x.s == name) and not (i in ok and tests) and not only_reads_items(x, name, fns):
            return False
    return True


def reads_test(n: Node, name: str, fns: list[str]) -> bool:
    # only_reads_items for a truth test n: name itself, or an operand of and, or and not in it,
    # whose value is only tested there
    if n.kind == "name" and n.s == name:
        return True
    if n.kind == "boolop" or (n.kind == "unary" and n.s == "not"):
        for x in n.kids:
            if not reads_test(x, name, fns):
                return False
        return True
    return only_reads_items(n, name, fns)


def binds_first(st: Node, name: str) -> bool:
    # does module-level statement st bind name for sure without reading it first: name = v (also
    # among other names), name: T = v, or an import of that name
    if st.kind == "import":
        return True  # (its alias: names_name())
    if st.kind != "assign" and not (st.kind == "annassign" and len(st.kids) == 3):
        return False
    for t in st.kids[:-1] if st.kind == "assign" else st.kids[:1]:
        if t.kind != "name":
            return False
    return not names_name(st.kids[-1], name)


def del_line(n: Node, name: str, fn: bool) -> int:
    # the line of a del statement in code n that deletes the module's name: outside functions and
    # classes (not fn), or in a function that declares it global; 0 if there is none
    if n.kind == "def":
        decl: dict[str, bool] = {}
        globals_in(n.kids[2].kids, decl)
        fn = name not in decl
    elif n.kind == "class" or n.kind == "subclass":
        fn = True
    elif n.kind == "del" and not fn:
        for t in n.kids:
            names: list[str] = []
            if t.kind == "name" or t.kind == "tuple" or t.kind == "list":
                names_in(t, names)
            if name in names:
                return n.line
    for k in n.kids:
        r = del_line(k, name, fn)
        if r > 0:
            return r
    return 0


def builtin_import(st: Node, a: Node) -> bool:
    # does alias a of import statement st bind a builtin module or a name of one: import os.path
    # binds os, a builtin module, but import collections.abc the Python package collections
    return not st.s.startswith("from.") and builtin_module(a.kids[0].s if st.s == "" else a.kids[1].s)


def builtin_of(path: str) -> str:
    # the builtin module that path, a builtin module or a name of one, is in
    if path == "collections.abc" or path.startswith("collections.abc."):
        return "collections.abc"
    return path[: path.find(".")] if "." in path else path


def known_path(p: str) -> bool:
    # a module attribute Pystachy implements: a CALLS entry, a modattr() value, a module, a
    # function builtin() handles itself (MODFUNCS), sys.float_info (whose attributes are
    # modattr() values), or sys.version_info
    if p in MODULES or p in MODATTRS or p in MODFUNCS or p == "sys.float_info" or p == "sys.implementation" or p == "sys.version_info" or p == "os.PathLike" or (p.startswith("errno.") and p[6:] in ERRNO):
        return True
    for k in CALLS:
        if k.startswith(p + "(") or k.startswith(p + "."):
            return True
    return False


def builtin_has(mod: str, x: str) -> bool:
    # may from mod import x name x, of Pystachy's builtin module mod
    if mod == "__future__":
        return x in FUTURE
    if mod == "typing":
        return x in TYPING
    if mod == "collections.abc":
        return x in ABCS or x in ABCSMORE  # (CPython's other names: rejected where imported)
    if mod == "dataclasses":
        return x == "dataclass"
    if mod == "ffi":
        return x in ("extern", "export", "string_at", "bytes_at", "load_library", "at", "c_buf", "c_float", "track", "untrack", "collected") or x in CTYPES
    return mod == "builtins" or known_path(mod + "." + x)  # (a builtin is checked where it is called)


def accel_try(st: Node) -> bool:
    # try: <import statements, then others> / except ImportError: (or ModuleNotFoundError),
    # without finally
    if st.kind != "try" or len(st.kids) < 2 or st.kids[1].kind != "except" or len(st.kids[0].kids) == 0 or st.kids[0].kids[0].kind != "import":
        return False
    seen = False
    for x in st.kids[0].kids:
        if x.kind != "import":
            seen = True
        elif seen:
            return False
    for h in st.kids[1:]:
        if h.kind == "block" and h.s == "finally":
            return False
        if h.kind == "except":
            ts = h.kids[0].kids if h.kids[0].kind == "tuple" else [h.kids[0]]
            for t in ts:
                if t.kind != "name" or (t.s != "ImportError" and t.s != "ModuleNotFoundError"):
                    return False
    return True


def catches_import(st: Node) -> bool:
    # may an except clause of try statement st catch ImportError (a bare except, or one naming it,
    # ModuleNotFoundError, Exception or BaseException)
    for h in st.kids[1:]:
        if h.kind == "except" and h.kids[0].kind == "omit":
            return True
        for t in (h.kids[0].kids if h.kids[0].kind == "tuple" else [h.kids[0]]) if h.kind == "except" else NOKIDS:
            if t.kind == "name" and (t.s == "ImportError" or t.s == "ModuleNotFoundError" or t.s == "Exception" or t.s == "BaseException"):
                return True
    return False


def is_main_guard(e: Node) -> bool:
    # __name__ == "__main__"
    if e.kind != "cmp" or e.s != "==":
        return False
    a = e.kids[0]
    b = e.kids[1]
    if a.kind == "str":
        c = a
        a = b
        b = c
    return a.kind == "name" and a.s == "__name__" and b.kind == "str" and b.s == "__main__"


def has_all(body: list[Node]) -> bool:
    # does a module's top-level code assign __all__ (which from m import * then takes)
    for st in body:
        if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s == "__all__":
            return True
    return False


def import_error(e: Node) -> str:
    # "ImportError" or "ModuleNotFoundError" if raise e raises it, else ""
    n = e.kids[0] if e.kind == "call" else e
    return n.s if n.kind == "name" and (n.s == "ImportError" or n.s == "ModuleNotFoundError") else ""


def may_end(n: Node, bare: bool) -> bool:
    # does n hold, outside the functions and classes it defines, a raise that re-raises (bare), or
    # else anything that may end the program: a raise, or a call of exit(), quit(), sys.exit(),
    # os._exit() or os.abort()
    if n.kind == "raise" and (len(n.kids) == 0 or not bare):
        return True
    for x in n.kids[:1] if n.kind == "call" and not bare else NOKIDS:
        if (x.kind == "name" and (x.s == "exit" or x.s == "quit")) or (x.kind == "attr" and (x.s == "exit" or x.s == "_exit" or x.s == "abort")):
            return True
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass":
        return False
    for k in n.kids:
        if may_end(k, bare):
            return True
    return False


def special_import(st: Node, a: Node) -> bool:
    # an import the loader recognizes where the name it binds is read: of a builtin module (import
    # os, import os.path as p), or from typing import TYPE_CHECKING
    if st.s == "":
        return builtin_import(st, a)
    return st.s == "from" and (a.kids[0].s == "typing.TYPE_CHECKING" or a.kids[0].s == "typing_extensions.TYPE_CHECKING")


def binds(body: list[Node], out: dict[str, bool], special: bool, pkg: str = "", deep: bool = True) -> None:
    # the names statements bind in their own scope (not inside the functions and classes they
    # define): assignments, del, def and class, except ... as, and imports (only with special those
    # special_import() recognizes; "*" for a star import; but in package pkg's code its own
    # from . import x of its submodule x, which binds x to that unless x is bound already); not in
    # their blocks unless deep
    for st in body:
        targets(st, out)
        if st.kind == "import":
            for a in st.kids:
                own = pkg != "" and a.s == a.kids[0].s[a.kids[0].s.rfind(".") + 1 :] and ((st.s == "from." and a.kids[1].s == "") or (st.s == "from" and a.kids[1].s == pkg))
                if (special or a.s == "*" or not special_import(st, a)) and not own:
                    out[a.s] = True
        elif st.kind == "del":
            for t in st.kids:
                if t.kind == "name":
                    out[t.s] = True
        elif st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            out[st.s] = True
            continue
        for kid in st.kids:
            if kid.kind == "block" and deep:
                binds(kid.kids, out, special, pkg)
            elif kid.kind == "except" and (special or not builtin_try(st)):
                if kid.s != "":
                    out[kid.s] = True
                binds(kid.kids[1].kids, out, special, pkg)


def builtin_try(st: Node) -> bool:
    # an optional import of builtin modules only (try: from typing import TYPE_CHECKING / except
    # ImportError: TYPE_CHECKING = False), whose except clauses never run (Loader.optional())
    for x in st.kids[0].kids if accel_try(st) else NOKIDS:
        for a in x.kids if x.kind == "import" else NOKIDS:
            if x.s.startswith("from.") or not (builtin_import(x, a) or a.kids[1].s == "typing_extensions"):
                return False
    return accel_try(st)


def surely_binds(st: Node, out: dict[str, bool], bound: dict[str, bool], deep: bool = True) -> None:
    # the names statement st binds for sure once it has run, at its own level and in a with block
    # (not in its other blocks); a del, also in those blocks, removes the names it may delete from
    # out and bound. Not deep: the statements in st's blocks have been through it already, with
    # the same bound (Loader.imports), so only a with block's are looked at again (for out)
    if st.kind != "for" and not (st.kind == "annassign" and len(st.kids) < 3):
        targets(st, out, False)  # (a := may not run: and, or, an if-else's arm)
    gone: dict[str, bool] = {}
    if st.kind == "import":
        for a in st.kids:
            if a.s != "*":
                out[a.s] = True
    elif st.kind == "def" or st.kind == "class" or st.kind == "subclass":
        out[st.s] = True
    elif st.kind == "with":
        for s in st.kids[-1].kids:
            surely_binds(s, out, bound)
    else:
        deleted([st] if deep or st.kind == "del" else [], gone)
    for nm in gone:
        for d in [out, bound]:
            if nm in d:
                del d[nm]


def specials(m: Mod, body: list[Node], top: int, sure: bool = False) -> None:
    # the names module m's code (body; top: the index of the top-level statement it is in, or -1 for
    # the top level; sure: the body of an optional import of builtin modules there) binds by the
    # imports special_import() recognizes, with what they bind, "" if two differ (Mod.spec), and the
    # top-level statement with the first that binds each for sure
    for i in range(len(body)):
        st = body[i]
        for a in st.kids if st.kind == "import" else NOKIDS:
            if special_import(st, a):
                t = a.kids[0].s if st.s == "" else "typing.TYPE_CHECKING"
                m.spec[a.s] = t if m.spec.get(a.s, t) == t else ""
                if (top < 0 or sure) and a.s not in m.specat:
                    m.specat[a.s] = i if top < 0 else top
        for kid in st.kids if st.kind != "def" and st.kind != "class" and st.kind != "subclass" else NOKIDS:
            if kid.kind == "block":
                specials(m, kid.kids, i if top < 0 else top, top < 0 and kid is st.kids[0] and builtin_try(st))
            elif kid.kind == "except":
                specials(m, kid.kids[1].kids, i if top < 0 else top)


def rebound(body: list[Node], special: bool) -> dict[str, bool]:
    # the names a module binds (but for special, by the imports special_import() recognizes), also
    # through a function's global statement: such a name is never taken for os, sys or TYPE_CHECKING
    out: dict[str, bool] = {}
    binds(body, out, special)
    for st in body:
        fns = [st] if st.kind == "def" else st.kids[0].kids if st.kind == "class" else st.kids[:0]
        for d in fns:
            if d.kind == "def":
                global_assigns(d.kids[2].kids, out, True)
    return out


def false_flag(body: list[Node]) -> int:
    # the index of module code body's top-level TYPE_CHECKING = False (the idiom that spares
    # importing typing), if no other statement binds or deletes TYPE_CHECKING, no star import may
    # and no global statement names it (no function rebinds it): module code after it, outside
    # class bodies, tests a constant False there (Loader.decide()); else -1. Code that assigns it
    # through the module, as another module's or its own after it imports itself, may assign only
    # False (Gen.store_name()) and may not delete it (Gen.del_name())
    at = -1
    for i in range(len(body)):
        st = body[i]
        if at < 0 and st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s == "TYPE_CHECKING" and st.kids[1].kind == "False":
            at = i
    names: dict[str, bool] = {}
    binds(body[:at] + body[at + 1 :] if at >= 0 else [], names, True)
    return at if at >= 0 and "TYPE_CHECKING" not in names and "*" not in names and not declares(body, "TYPE_CHECKING") else -1


def sole_binding(body: list[Node], at: int, name: str) -> bool:
    # is body[at], a top-level statement of module code body, the only one that binds or deletes
    # name, where no star import may and no global statement names it (no function rebinds it)
    names: dict[str, bool] = {}
    binds(body[:at] + body[at + 1 :], names, True)
    return name not in names and "*" not in names and not declares(body, name)


def declares(body: list[Node], name: str) -> bool:
    # does a global statement in body, also in the functions and classes it defines, name name
    for st in body:
        if (st.kind == "global" and refers(st, name)) or declares(st.kids, name):
            return True
    return False


def own_specials(d: Node) -> Mod:
    # what def d binds by its own imports that special_import() recognizes (Mod.spec, as specials()
    # finds it), and its other names: its parameters, globals and what it binds otherwise
    # (Mod.rebound)
    f = Mod("", "", "")
    body = d.kids[2].kids
    specials(f, body, -1)
    binds(body, f.rebound, False)
    globals_deep(body, f.rebound)
    for p in d.kids[0].kids:
        f.rebound[p.s] = True
    return f


def scope_names(st: Node) -> dict[str, bool]:
    # the names a def (its parameters and what its body binds, but its globals) or a class body binds
    # in its own scope, where they hide the module's names
    out: dict[str, bool] = {}
    body = st.kids[2].kids if st.kind == "def" else st.kids[0].kids
    decl: dict[str, bool] = {}
    if st.kind == "def":
        for p in st.kids[0].kids:
            out[p.s] = True
        globals_in(body, decl)
    binds(body, out, True)
    for x in body:
        bound_in(x, out)
    for nm in decl:
        if nm in out:
            del out[nm]
    return out


def bound_in(n: Node, out: dict[str, bool]) -> None:
    # the names that code n binds by :=, also in its comprehensions, by a match statement's captures
    # or by a type statement (not in the functions, classes and lambdas it defines): the compiler
    # rejects these, but in code that is dropped they still make the names local
    if n.kind == "walrus" or n.kind == "typealias" or n.kind == "pattern":
        for nm in n.s.split():
            out[nm] = True
    for k in n.kids if n.kind != "def" and n.kind != "class" and n.kind != "subclass" and n.kind != "lambda" else NOKIDS:
        bound_in(k, out)


def targets(st: Node, out: dict[str, bool], walrus: bool = True) -> None:
    # the names statement st assigns itself (not in its blocks), with walrus those its := bind
    k = st.kind
    if k == "assign" or k == "annassign" or k == "augassign" or k == "for" or k == "compfor" or k == "with":
        if k == "with":
            for it in st.kids[:-1]:
                if len(it.kids) == 2:
                    target_names(it.kids[1], out)
        for i in range(len(st.kids) - 1 if k == "assign" else 0 if k == "with" else 1):
            target_names(st.kids[i], out)
    if walrus:
        stmt_walrus(st, out)


def collect(body: list[Node], out: dict[str, bool]) -> None:
    # Python's rule: a name assigned anywhere in a function is local to it (except ... as e too),
    # but in the defs and classes in it, scopes of their own
    for st in body:
        targets(st, out)
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        for kid in st.kids:
            if kid.kind == "block":
                collect(kid.kids, out)
            elif kid.kind == "except":
                if kid.s != "":
                    out[kid.s] = True
                collect(kid.kids[1].kids, out)

def bind_line(body: list[Node], nm: str) -> int:
    # the line of the first statement in body that assigns nm, as collect finds them, or -1
    for st in body:
        one: dict[str, bool] = {}
        targets(st, one)
        if nm in one:
            return st.line
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        for kid in st.kids:
            ln = -1
            if kid.kind == "block":
                ln = bind_line(kid.kids, nm)
            elif kid.kind == "except":
                ln = kid.line if kid.s == nm else bind_line(kid.kids[1].kids, nm)
            if ln >= 0:
                return ln
    return -1

def mark(names: list[str], sure: dict[str, bool], maybe: dict[str, bool], added: list[str]) -> None:
    # names are bound: added gets those that were not surely bound
    for nm in names:
        maybe[nm] = True
        if nm not in sure:
            sure[nm] = True
            added.append(nm)


def calls(n: Node, m: Mod) -> bool:
    # may statement n call a function of module m when it runs: it names one, or a class (a
    # decorator too), apart from the bodies of the functions it defines
    k = m.kinds.get(n.s.split(".")[0], "") if n.kind == "name" or n.kind == "deco" else ""
    if k == "f" or k == "c" or k.startswith("a:" + m.q):
        return True
    for x in n.kids:
        if not (n.kind == "def" and x.kind == "block") and calls(x, m):
            return True
    return False


def top_bindings(body: list[Node]) -> dict[str, int]:
    # how many module-level statements bind each name
    count: dict[str, int] = {}
    for st in body:
        names: dict[str, bool] = {}
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass" or st.kind == "typealias":
            names[st.s] = True
        elif st.kind != "import":
            collect([st], names)
        for a in st.kids if st.kind == "import" else []:
            names[a.s] = True
        for nm in names:
            count[nm] = count.get(nm, 0) + 1
    return count


# the kinds of the nodes that may bind a name, which constant_writes counts (targets' and its own)
BINDERS: dict[str, bool] = {"assign": True, "annassign": True, "augassign": True, "for": True, "compfor": True, "with": True,
                            "def": True, "class": True, "subclass": True, "except": True, "walrus": True, "typealias": True,
                            "global": True, "import": True, "del": True}


def constant_writes(n: Node, count: dict[str, int], local: bool = True) -> None:
    # Count every binding in the qualified program, including module-attribute stores in other
    # modules. Local bindings with the same spelling as a main-module name conservatively count
    # too, except where local is False (program_writes): there a def's or class's own body counts
    # only its global declarations. A global declaration or deletion excludes a name even without
    # an accompanying store.
    if not local and (n.kind == "def" or n.kind == "class" or n.kind == "subclass"):
        if n.s != "":
            count[n.s] = count.get(n.s, 0) + 1
        global_decls(n, count)
        return
    if n.kind in BINDERS:  # (no dict made at the other nodes, which bind none)
        names: dict[str, bool] = {}
        targets(n, names, False)  # (this traversal counts each walrus node itself, once)
        if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "except" or n.kind == "walrus" or n.kind == "typealias":
            if n.s != "":
                names[n.s] = True
        if n.kind == "global" or n.kind == "import":
            for k in n.kids:
                names[k.s] = True
        if n.kind == "del":
            gone: list[str] = []
            for k in n.kids:
                names_in(k, gone)
            for nm in gone:
                names[nm] = True
        for nm in names:
            count[nm] = count.get(nm, 0) + 1
    for k in n.kids:
        constant_writes(k, count, local)


def global_decls(n: Node, count: dict[str, int]) -> None:
    # count each name that a global declaration in n declares, once per declaration
    if n.kind == "global":
        for k in n.kids:
            count[k.s] = count.get(k.s, 0) + 1
    for k in n.kids:
        global_decls(k, count)


def program_writes(mods: list[Mod]) -> dict[str, int]:
    # constant_writes of modules mods: the bindings that keep a module global from being a
    # constant. Lib's _pystachy_percent (PERCENT), which the loader adds where a module formats
    # with % at run time, binds no other module's global, and no default or decorator of its
    # binds a name: its functions' locals (fmt, key) must not keep a program's global of their
    # spelling from being one (a format module_strs gives, fmt % vars(x) in Gen.refl_percent)
    count: dict[str, int] = {}
    for m in mods:
        constant_writes(m.body, count, m.name != PERCENT)
    return count


def module_assigns(body: list[Node], found: dict[str, list[Node]], copies: list[Node], top: bool) -> None:
    # the values of the direct assignments x = v of module code body, also in the branches of its
    # if statements, in order, for each name; and, at its top level, its from-imports of a name
    for st in body:
        if st.kind == "if":
            module_assigns(st.kids[1].kids, found, copies, False)
            module_assigns(st.kids[2].kids, found, copies, False)
        elif st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name":
            if st.s == "from" and st.kids[1].kind == "name" and top:
                copies.append(st)
            elif st.s != "from":
                if st.kids[0].s not in found:
                    found[st.kids[0].s] = []
                found[st.kids[0].s].append(st.kids[1])


def module_values(mods: list[Mod], values: dict[str, Node], owners: dict[str, Mod], alts: dict[str, list[Node]]) -> None:
    # The module globals that one direct module-level assignment binds (x = v, also x: Final = v,
    # which typing_forms makes that), or a from-import of another such name: the value v and the
    # module whose code binds it, which field inference reads the global's type from (Gen.guess).
    # Like module_strs's, a name that any other binding writes is not one. So also a global that
    # the branches of module-level if statements bind (as mypyc's rtypes.py binds
    # c_pyssize_t_rprimitive under if IS_32_BIT_PLATFORM: and else:), each binding a direct
    # assignment: its first value, and its others (alts), which guess types alike
    count = program_writes(mods)
    copies: list[Node] = []
    for m in mods:
        found: dict[str, list[Node]] = {}
        own: list[Node] = []
        module_assigns(m.body.kids, found, own, True)
        for st in own:
            if count.get(st.kids[0].s, 0) == 1:
                copies.append(st)
        for nm in found:
            if count.get(nm, 0) == len(found[nm]):
                values[nm] = found[nm][0]
                owners[nm] = m
                if len(found[nm]) > 1:
                    alts[nm] = found[nm][1:]
    more = True
    while more:
        more = False
        for st in copies:
            if st.kids[0].s not in values and st.kids[1].s in values:
                values[st.kids[0].s] = values[st.kids[1].s]
                owners[st.kids[0].s] = owners[st.kids[1].s]
                more = True


def module_ints(mods: list[Mod], at: dict[str, int]) -> dict[str, str]:
    # Only a single, direct module-level assignment of an int literal, or a from-import of
    # another such name, qualifies. Keep the stores and all flow checks: the literal replaces
    # the value load only, so a read before initialization still raises the usual error.
    count = program_writes(mods)
    out: dict[str, str] = {}
    copies: list[Node] = []
    for m in mods:
        for st in m.body.kids:
            if st.kind != "assign" or len(st.kids) != 2 or st.kids[0].kind != "name" or count.get(st.kids[0].s, 0) != 1:
                continue
            e = st.kids[1]
            val = e.s if e.kind == "int" else ""
            if e.kind == "unary" and (e.s == "-" or e.s == "+") and e.kids[0].kind == "int":
                val = ("-" if e.s == "-" else "") + e.kids[0].s
            if val != "" and int_fits(val):
                out[st.kids[0].s] = val
                at[st.kids[0].s] = st.line
            elif st.s == "from" and e.kind == "name":
                copies.append(st)
    more = True
    while more:
        more = False
        for st in copies:
            nm = st.kids[0].s
            if nm not in out and st.kids[1].s in out:
                out[nm] = out[st.kids[1].s]
                at[nm] = st.line
                more = True
    return out


def module_anns(mods: list[Mod], out: dict[str, Node]) -> None:
    # The module globals that one module-level annotated assignment binds (x: T = v, also
    # x: Final[T] = v), which nothing else binds: their annotations, by which field inference
    # types a read of the global (Gen.guess). As for module_strs, a name that any other binding
    # writes is not one.
    count = program_writes(mods)
    for m in mods:
        for st in m.body.kids:
            if st.kind == "annassign" and len(st.kids) == 3 and st.kids[0].kind == "name" and count.get(st.kids[0].s, 0) == 1:
                out[st.kids[0].s] = st.kids[1]


def module_strs(mods: list[Mod], tuples: dict[str, list[str]]) -> dict[str, str]:
    # The module globals that one direct module-level assignment binds to a str literal, or a
    # from-import of another such name: their text, which str.format() of the name reads as
    # a literal format (Gen.str_format). The name is still read, with its usual checks. Those
    # bound so to a tuple of str literals go to tuples, with its items: the attribute names
    # functools.wraps()'s assigned gives (Gen.wrap_names: WRAPPER_ASSIGNMENTS)
    count = program_writes(mods)
    out: dict[str, str] = {}
    copies: list[Node] = []
    for m in mods:
        for st in m.body.kids:
            if not ((st.kind == "assign" and len(st.kids) == 2) or (st.kind == "annassign" and len(st.kids) == 3)) or st.kids[0].kind != "name" or count.get(st.kids[0].s, 0) != 1:
                continue
            if st.kids[-1].kind == "str":
                out[st.kids[0].s] = st.kids[-1].s
            elif st.kids[-1].kind == "tuple" and all(x.kind == "str" for x in st.kids[-1].kids):
                tuples[st.kids[0].s] = [x.s for x in st.kids[-1].kids]
            elif st.kind == "assign" and st.s == "from" and st.kids[1].kind == "name":
                copies.append(st)
    more = True
    while more:
        more = False
        for st in copies:
            if st.kids[0].s not in out and st.kids[1].s in out:
                out[st.kids[0].s] = out[st.kids[1].s]
                more = True
            if st.kids[0].s not in tuples and st.kids[1].s in tuples:
                tuples[st.kids[0].s] = tuples[st.kids[1].s]
                more = True
    return out
def reads_builtin(n: Node, name: str, hidden: bool, mods: dict[str, bool]) -> bool:
    # may code n read builtin name (iter or next): a name node that no scope around it binds
    # (hidden: one does; a class body's or a comprehension's own names do not hide it here),
    # name of the builtins module (mods: the names that import it) or from builtins import name.
    # Count iter() even in an annotated __iter__: later Any/alias resolution can erase its
    # return annotation and require an iterator object. Concrete iter_ret lowering may still
    # step through a list directly; loading the helper does not change that optimization.
    k = n.kind
    if k == "name":
        return n.s == name and not hidden
    if k == "attr" and n.s == name and n.kids[0].kind == "name" and n.kids[0].s in mods:
        return True
    if k == "import":
        return len([a for a in n.kids if a.kids[0].s == "builtins." + name]) > 0
    inner = hidden  # (of a function's body; its defaults, annotations and decorators run outside)
    if k == "def" and hidden:
        decl: dict[str, bool] = {}
        globals_in(n.kids[2].kids, decl)
        inner = name not in decl  # (global name: the module's, which may not bind it)
    elif k == "def":
        inner = name in scope_names(n)
    elif k == "lambda" and not hidden:
        inner = len([p for p in n.kids[0].kids if p.s == name]) > 0
    for i in range(len(n.kids)):
        body = (k == "def" and i == 2) or (k == "lambda" and i == 1)
        if reads_builtin(n.kids[i], name, inner if body else hidden, mods):
            return True
    return False


def module_reads(body: Node, name: str) -> bool:
    # may a module's code read builtin name (reads_builtin)? A module-level binding of the name,
    # also by a function's global statement, is what the module's code reads (Gen.bound)
    top: dict[str, bool] = {name: True}  # (where no name node is the name: no scope reads it so)
    if mentions(body, [name]):
        top = {}
        binds(body.kids, top, True)
        fn_globals(body, top)
    mods: dict[str, bool] = {}
    builtins_names(body, mods)
    return reads_builtin(body, name, name in top, mods)


def range_values(n: Node, fine: int) -> bool:
    # may code n use the builtin range as a value, an object of lib's class (Loader.program)? Any
    # read of the name may, but the callee of a range(...) that the compiler steps through itself:
    # the iterable of a for loop or of a comprehension's for clause, after a single in or not in,
    # a consumer's argument (RANGE_TAKERS, RANGE_METHODS), a starred item of a list or tuple
    # display, the value of a starred target or a list slice, yield from's, and also reversed()'s
    # there and that of map() or filter() of one iterable there. fine: n is in such a place (2: a
    # generator expression's first iterable, where a reversed() would be a value); a string
    # annotation that names range may use it. (A false True only loads the module, a false False
    # leaves range() its old error.) Only reading the tree, it makes nothing
    k = n.kind
    if k == "name":
        return n.s == "range"
    kids = n.kids
    if k == "str":
        return fine < 0 and "range" in n.s  # (an annotation's text)
    if k == "call" and kids[0].kind == "name" and kids[0].s == "range":
        if fine <= 0:
            return True
        for i in range(1, len(kids)):
            if range_values(kids[i], 0):
                return True
        return False
    how = 0  # (the call's arguments where range(...) is no value, as RANGE_TAKERS says, or 4: the
    # first, 5: the second at level 2)
    if k == "call" and kids[0].kind == "attr":
        how = RANGE_METHODS.get(kids[0].s, 0)
    elif k == "call" and kids[0].kind == "name":
        f = kids[0].s
        how = RANGE_TAKERS.get(f, 0)
        if fine == 1 and f == "reversed" and len(kids) == 2:
            how = 4
        elif fine == 1 and (f == "map" or f == "filter") and len(kids) == 3:
            how = 5
    if how != 0:
        npos = 0
        for i in range(1, len(kids)):
            if kids[i].kind != "kw" and kids[i].kind != "starred" and kids[i].kind != "dstar":
                npos += 1
        if range_values(kids[0], 0):
            return True
        at = 0
        for i in range(1, len(kids)):
            a = kids[i]
            ok = 0
            if a.kind != "kw" and a.kind != "starred" and a.kind != "dstar":
                at += 1
                if how == 3 or ((how == 1 or how == 4 or (how == 2 and npos == 1)) and at == 1):
                    ok = 1
                elif how == 5 and at == 2:
                    ok = 2
            if range_values(a, ok):
                return True
        return False
    for i in range(len(kids)):
        x = kids[i]
        ok = -1 if fine < 0 else 0  # (the rest of an annotation)
        if (k == "for" and i == 1) or (k == "compfor" and n.s == "" and i == 1) or (k == "yield" and n.s == "from"):
            ok = 1
        elif k == "listcomp" and n.s != "async" and i == 2:
            ok = 2 if n.s == "gen" else 1
        elif k == "cmp" and (n.s == "in" or n.s == "not in") and i == 1:
            ok = 1
        elif k == "assign" and len(kids) == 2 and i == 1 and (kids[0].kind == "slice" or starred_target(kids[0])):
            ok = 1
        elif ((k == "param" or k == "starparam" or k == "dstarparam") and i == 0) or (k == "def" and i == 1) or (k == "annassign" and i == 1):
            ok = -1  # (an annotation)
        elif (k == "list" or k == "tuple") and x.kind == "starred":
            if range_values(x.kids[0], 1):
                return True
            continue
        if range_values(x, ok):
            return True
    return False


def complex_values(n: Node, ann: bool) -> bool:
    # may code n make or name a complex number, an object of lib's class (Loader.program): an
    # imaginary literal, or a read of the name complex, also in a string annotation (ann: n is in
    # an annotation). A false True only loads the module
    k = n.kind
    if k == "complex" or (k == "name" and n.s == "complex"):
        return True
    if k == "str":
        return ann and "complex" in n.s
    for i in range(len(n.kids)):
        a = ann or ((k == "param" or k == "starparam" or k == "dstarparam") and i == 0) or (k == "def" and i == 1) or (k == "annassign" and i == 1)
        if complex_values(n.kids[i], a):
            return True
    return False


def percent_values(n: Node) -> bool:
    # may code n %-format a value that only the run time knows (Loader.program)? A % of a str
    # literal may, and a % or %= of operands that are no number literals; not i % 2, which is
    # arithmetic. Only reading the tree (a false True only loads the module)
    if (n.kind == "binop" or n.kind == "augassign") and n.s == "%" and len(n.kids) == 2:
        if n.kids[0].kind == "str" or not (number_literal(n.kids[0]) or number_literal(n.kids[1])):
            return True
    for k in n.kids:
        if percent_values(k):
            return True
    return False


def number_literal(n: Node) -> bool:
    # is n an int or float literal, or one negated
    return n.kind == "int" or n.kind == "float" or (n.kind == "unary" and n.s == "-" and len(n.kids) == 1 and number_literal(n.kids[0]))


def zip_packs(n: Node) -> bool:
    # may code n call the builtin zip() with a starred argument, zip(*rows), whose iterables lib's
    # generator steps through where only the run time knows how many (Loader.program)? Any call of
    # the name so may (a false True only loads the module); only reading the tree
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == "zip" and len([k for k in n.kids[1:] if k.kind == "starred"]) > 0:
        return True
    for k in n.kids:
        if zip_packs(k):
            return True
    return False


def object_values(n: Node) -> bool:
    # may code n call the builtin object(), which makes an object of lib's class (Loader.program)?
    # Any call of the name may (a false True only loads the module); only reading the tree
    if n.kind == "call" and n.kids[0].kind == "name" and n.kids[0].s == "object":
        return True
    for k in n.kids:
        if object_values(k):
            return True
    return False


def builtins_names(n: Node, out: dict[str, bool]) -> None:
    # the names that an import of the builtins module in n binds (import builtins as b)
    for a in n.kids if n.kind == "import" and n.s == "" else NOKIDS:
        if a.kids[0].s == "builtins":
            out[a.s] = True
    for k in n.kids:
        builtins_names(k, out)


def needs_eh(body: list[Node]) -> bool:
    # does body need exception handling or with-file cleanup, also in the functions and classes
    # it defines (a class with bases is a subclass node whose first kid is the class)
    for st in body:
        if st.kind == "try" or st.kind == "with":
            return True
        for kid in st.kids if st.kind != "subclass" else st.kids[0].kids:
            if kid.kind == "block" and needs_eh(kid.kids):
                return True
    return False


def defines(n: Node, name: str) -> bool:
    # does code n define a function name anywhere (also in the functions and classes it defines)
    if n.kind == "def" and n.s == name:
        return True
    for k in n.kids:
        if defines(k, name):
            return True
    return False


def protocol_iterates(body: Node) -> bool:
    # does module body declare a Protocol class whose methods iterate (an __iter__ or __next__,
    # or an Iterator or Iterable annotation): the tables of its interface call iter() of builtin
    # containers, whose iterators lib's module makes (interfaces.py). The names an import binds
    # to these (from typing import Protocol as P) count too: a false True only loads the module
    names: dict[str, str] = {"Protocol": "Protocol", "Iterator": "Iterator", "Iterable": "Iterable"}
    typing_aliases(body, names)
    iters = [k for k in names if names[k] != "Protocol"]
    for st in body.kids:
        if st.kind != "subclass" or not any([protocol_named(b, names) for b in st.kids[1:]]):
            continue
        if defines(st.kids[0], "__iter__") or defines(st.kids[0], "__next__") or mentions(st.kids[0], iters) or iter_named(st.kids[0]):
            return True
    return False


def iter_names(bodies: list[Node]) -> list[str]:
    # the names that stand for Iterable in the modules bodies: the name itself, one a from-import
    # binds to it (from typing import Iterable as It) and a type alias that names it (Ints =
    # Iterable[int]), also another module's (Ints = aliases.Ints; from aliases import Ints as
    # Far). A name counts in every module: a false one only gives iter_fields a false True
    binds: list[tuple[str, str]] = []
    for body in bodies:
        from_imports(body, binds)
    iters = ["Iterable"]
    # the aliases, wherever a module binds them: a postponed annotation may name one that a
    # later statement binds, which may itself name a later one, or one of a module read later
    grew = True
    while grew:
        grew = False
        for bind in binds:
            if bind[1] in iters and bind[0] not in iters:
                iters.append(bind[0])
                grew = True
        for body in bodies:
            for st in body.kids:
                v = st.kids[-1] if (st.kind == "assign" and len(st.kids) == 2) or (st.kind == "annassign" and len(st.kids) == 3) else None
                nm = st.kids[0].s if v is not None and st.kids[0].kind == "name" else ""
                if st.kind == "typealias" and len(st.kids) > 0:
                    # (type Ints = Iterable[int], and Ints: TypeAlias = "Iterable[int]" as the loader
                    # holds it: the alias's name, and its value in the node of its type parameters)
                    v = st.kids[0].kids[0]
                    nm = st.s
                if v is not None and nm != "" and nm not in iters and (mentions(v, iters) or iterable_named(v, iters)):
                    iters.append(nm)
                    grew = True
    return iters


def from_imports(n: Node, out: list[tuple[str, str]]) -> None:
    # the names that code n's from-imports bind, each with its name in the module it is from
    # (from aliases import Ints as Far: Far, Ints), also in its if and try statements and its
    # functions
    if n.kind == "import" and n.s == "from":
        for a in n.kids:
            out.append((a.s, a.kids[0].s[len(a.kids[1].s) + 1 :]))
    for k in n.kids:
        from_imports(k, out)


def iter_fields(body: Node, iters: list[str]) -> bool:
    # does a class of module body declare a field with an annotation that names Iterable (span:
    # Iterable[int]) or another name that stands for it in the program (iters: iter_names of
    # its modules): a compilation that holds these as stored interfaces (diagnostics.ITERFIELDS)
    # calls iter() of builtin containers in their tables, as an iterating Protocol's does
    # (protocol_iterates). A false True only loads the module, after compiling a rejected
    # program a second time
    for st in body.kids:
        if st.kind == "class" or st.kind == "subclass":
            for d in (st.kids[0] if st.kind == "subclass" else st).kids[0].kids:
                if d.kind == "annassign" and d.kids[0].kind == "name" and (mentions(d.kids[1], iters) or iterable_named(d.kids[1], iters)):
                    return True
    return False


def iterable_named(n: Node, iters: list[str]) -> bool:
    # does code n name Iterable, or another name of iters, as a module's attribute
    # (typing.Iterable[int], aliases.Ints) or in a string annotation (from typing import
    # Iterable as It: "It[int]"; any string that holds the name counts)
    if (n.kind == "attr" and (n.s == "Iterable" or n.s in iters)) or (n.kind == "str" and any([k in n.s for k in iters])):
        return True
    return any([iterable_named(k, iters) for k in n.kids])


def typing_aliases(n: Node, out: dict[str, str]) -> None:
    # the names that code n's from-imports bind to Protocol, Iterator or Iterable of typing,
    # typing_extensions or collections.abc (also in its functions), to that name
    if n.kind == "import" and n.s == "from":
        for a in n.kids:
            mod = a.kids[1].s
            x = a.kids[0].s[len(mod) + 1 :]
            if (mod == "typing" or mod == "typing_extensions" or mod == "collections.abc") and (x == "Protocol" or x == "Iterator" or x == "Iterable"):
                out[a.s] = x
    for k in n.kids:
        typing_aliases(k, out)


def iter_named(n: Node) -> bool:
    # does code n name Iterator or Iterable as a module's attribute (typing.Iterator[int]) or in
    # a string annotation
    if (n.kind == "attr" and (n.s == "Iterator" or n.s == "Iterable")) or (n.kind == "str" and ("Iterator" in n.s or "Iterable" in n.s)):
        return True
    for k in n.kids:
        if iter_named(k):
            return True
    return False


def protocol_named(b: Node, names: dict[str, str]) -> bool:
    # does base b name Protocol, also subscripted (Protocol[T], typing.Protocol), or a name an
    # import binds to it (names: typing_aliases')
    if b.kind == "index":
        b = b.kids[0]
    return (b.kind == "name" and b.s in names and names[b.s] == "Protocol") or (b.kind == "attr" and b.s == "Protocol")


def name_nodes(n: Node, out: dict[str, bool]) -> None:
    # the names of every name node in n
    if n.kind == "name":
        out[n.s] = True
    for k in n.kids:
        name_nodes(k, out)


def calls_init(n: Node) -> bool:
    # does n hold a call of an __init__ method (outside the functions and classes it defines)
    if n.kind == "call" and n.kids[0].kind == "attr" and n.kids[0].s == "__init__":
        return True
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return False
    for k in n.kids:
        if calls_init(k):
            return True
    return False


def reads(n: Node, name: str) -> bool:
    # does code n read name in its own scope where it may run: not after a return, raise, break or
    # continue of its block, as a list comprehension's own variable, in an annotation, which a
    # function does not evaluate, or in the functions and classes it defines
    k = n.kind
    if k == "name":
        return n.s == name
    if k == "def" or k == "class" or k == "subclass" or k == "lambda":
        return False
    if k == "listcomp":
        names: list[str] = []
        comp_names(n, names)
        if name in names:
            return reads(n.kids[2], name)
    for i in range(len(n.kids)):
        if not (k == "annassign" and i == 1) and reads(n.kids[i], name):
            return True
        x = n.kids[i].kind
        if k == "block" and (x == "return" or x == "raise" or x == "break" or x == "continue"):
            return False
    return False


def read_names(n: Node, out: dict[str, bool]) -> None:
    # every name that reads(n, name) finds, in one walk of n
    k = n.kind
    if k == "name":
        out[n.s] = True
        return
    if k == "def" or k == "class" or k == "subclass" or k == "lambda":
        return
    names: list[str] = []
    if k == "listcomp":
        comp_names(n, names)
    for i in range(len(n.kids)):
        if k == "listcomp" and i != 2:
            # (a name its targets bind counts only in its first iterable)
            inner: dict[str, bool] = {}
            read_names(n.kids[i], inner)
            for nm in inner:
                if nm not in names:
                    out[nm] = True
        elif not (k == "annassign" and i == 1):
            read_names(n.kids[i], out)
        x = n.kids[i].kind
        if k == "block" and (x == "return" or x == "raise" or x == "break" or x == "continue"):
            return


def local_types(body: list[Node], out: dict[str, Node]) -> None:
    # a type for the names a function's body binds (not in the functions and classes it defines):
    # the annotation of one, or the type of a constant one is assigned
    for st in body:
        v = st.kids[-1] if st.kind == "assign" else st
        if v.kind == "unary" and v.s == "-":
            v = mk("int", "", v.line, []) if v.kids[0].kind == "True" or v.kids[0].kind == "False" else v.kids[0]  # (-True is -1)
        t = v.kind if v.kind == "int" or v.kind == "float" or v.kind == "str" else "bool" if v.kind == "True" or v.kind == "False" else ""
        for x in st.kids[:-1] if st.kind == "assign" and t != "" else NOKIDS:
            if x.kind == "name" and x.s not in out:
                out[x.s] = mk("name", t, st.line, [])
        if st.kind == "annassign" and st.kids[0].kind == "name" and st.kids[0].s not in out:
            out[st.kids[0].s] = st.kids[1]
        for kid in st.kids if st.kind != "def" and st.kind != "class" and st.kind != "subclass" else NOKIDS:
            if kid.kind == "block":
                local_types(kid.kids, out)
            elif kid.kind == "except":
                local_types(kid.kids[1].kids, out)


def refers(n: Node, name: str) -> bool:
    # does n read name (outside the functions and classes it defines)
    if n.kind == "name" and n.s == name:
        return True
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return False
    for k in n.kids:
        if refers(k, name):
            return True
    return False


def first_use(n: Node, names: dict[str, bool], now: bool) -> Node | None:
    # the first name node of n that is one of names, or decorator that starts with one; with now,
    # only in the code that runs when n does: not in the bodies of the functions it defines (but
    # in their decorators, defaults and annotations, a class body, and a lambda's body, which what
    # it is given to may call)
    if (n.kind == "name" and n.s in names) or (n.kind == "deco" and n.s.split(".")[0] in names):
        return n
    for i in range(len(n.kids)):
        if not (now and n.kind == "def" and i == 2):
            r = first_use(n.kids[i], names, now)
            if r is not None:
                return r
    return None


def deferred_use(n: Node, names: dict[str, bool]) -> Node | None:
    # first_use() in the lambdas and generator expressions of the code that runs when n does (not
    # in the bodies of the functions it defines), which run when what holds them calls or
    # iterates them: then, or later
    if n.kind == "lambda" or (n.kind == "listcomp" and n.s == "gen"):
        return first_use(n, names, False)
    for i in range(len(n.kids)):
        if not (n.kind == "def" and i == 2):
            r = deferred_use(n.kids[i], names)
            if r is not None:
                return r
    return None


def all_imports(body: list[Node], out: list[str]) -> None:
    # the user modules that body imports, in its functions too
    for st in body:
        if st.kind == "uimport":
            for x in st.kids:
                out.append(x.s)
        for kid in st.kids:
            if kid.kind == "block":
                all_imports(kid.kids, out)
            elif kid.kind == "except":
                all_imports(kid.kids[1].kids, out)


def imports_user(n: Node) -> bool:
    # does code n (also in its functions and classes) import a module that is not builtin, whose
    # code, or that of the modules it imports, may run there
    for a in n.kids if n.kind == "import" else NOKIDS:
        if n.s.startswith("from.") or not (builtin_import(n, a) or a.kids[1].s == "typing_extensions"):
            return True
    for k in n.kids:
        if imports_user(k):
            return True
    return False


def top_imports(body: list[Node]) -> list[str]:
    # the user modules that module-level code (body, not its functions) imports
    out: list[str] = []
    for st in body:
        if st.kind == "uimport":
            for x in st.kids:
                out.append(x.s)
        elif st.kind != "def" and st.kind != "class":
            for kid in st.kids:
                if kid.kind == "block":
                    out.extend(top_imports(kid.kids))
                elif kid.kind == "except":
                    out.extend(top_imports(kid.kids[1].kids))
    return out


def deleted(body: list[Node], out: dict[str, bool], defs: bool = False) -> None:
    # the names that del statements in body unbind (not in functions), and the end of an except
    # clause that binds a name (except E as e: e is unbound after it); with defs, also those its
    # def and class statements bind
    for st in body:
        if defs and (st.kind == "def" or st.kind == "class" or st.kind == "subclass"):
            out[st.s] = True
        if st.kind == "del":
            names: list[str] = []
            for t in st.kids:
                if t.kind == "name" or t.kind == "tuple" or t.kind == "list":
                    names_in(t, names)
            for nm in names:
                out[nm] = True
        if st.kind != "def" and st.kind != "class":
            for kid in st.kids:
                if kid.kind == "block":
                    deleted(kid.kids, out, defs)
                elif kid.kind == "except":
                    if kid.s != "":
                        out[kid.s] = True
                    deleted(kid.kids[1].kids, out, defs)


def del_targets(n: Node, out: dict[str, bool]) -> None:
    # the names that the del statements of code n unbind (not those of the functions, lambdas and
    # classes it defines; not an except clause's name, which deleted also gives)
    k = n.kind
    if k == "def" or k == "class" or k == "subclass" or k == "lambda":
        return
    if k == "del":
        names: list[str] = []
        for t in n.kids:
            if t.kind == "name" or t.kind == "tuple" or t.kind == "list":
                names_in(t, names)
        for nm in names:
            out[nm] = True
    for kid in n.kids:
        del_targets(kid, out)


def except_targets(n: Node, out: dict[str, bool]) -> None:
    # the names that the except clauses of code n bind (except E as name), which the end of the
    # clause unbinds (not those of the functions, lambdas and classes it defines)
    k = n.kind
    if k == "def" or k == "class" or k == "subclass" or k == "lambda":
        return
    if k == "except" and n.s != "":
        out[n.s] = True
    for kid in n.kids:
        except_targets(kid, out)


def none_assigns(body: list[Node], out: dict[str, list[Node]]) -> None:
    # every value module-level code (body, not its functions) assigns to each name; a name bound
    # any other way (for, with, +=, an annotation, unpacking, :=) gets an "omit" node
    for st in body:
        k = st.kind
        if k == "assign":
            for t in st.kids[:-1]:
                names: list[str] = []
                names_in(t, names)
                for nm in names:
                    if nm not in out:
                        out[nm] = []
                    out[nm].append(st.kids[-1] if t.kind == "name" else mk("omit", "", st.line, []))
        elif k == "annassign" or k == "augassign" or k == "for" or k == "with":
            asg: dict[str, bool] = {}
            collect([st], asg)
            for nm in asg:
                if nm not in out:
                    out[nm] = []
                out[nm].append(mk("omit", "", st.line, []))
        w: dict[str, bool] = {}
        stmt_walrus(st, w)  # (x := v)
        for nm in w:
            if nm not in out:
                out[nm] = []
            out[nm].append(mk("omit", "", st.line, []))
        for kid in st.kids:
            if kid.kind == "block" and st.kind != "def" and st.kind != "class":
                none_assigns(kid.kids, out)
            elif kid.kind == "except":
                if kid.s != "":
                    if kid.s not in out:
                        out[kid.s] = []
                    out[kid.s].append(mk("omit", "", kid.line, []))
                none_assigns(kid.kids[1].kids, out)


def runs_late(v: Node, x: str) -> bool:
    # does lambda or generator expression v name x in the code that runs where v runs, not where
    # it is made: a lambda's body (not its defaults), a generator expression's code but its first
    # iterable
    if v.kind == "lambda":
        return names_name(v.kids[1], x)
    if v.kind == "listcomp" and v.s == "gen":
        return len([j for j in range(len(v.kids)) if j != 2 and names_name(v.kids[j], x)]) > 0
    return False


def clause_reader(top: list[Node], h: Node, x: str) -> str:
    # what runs in the handler of except clause h (except E as x) of module code top and reads the
    # module's global x, not the variable of its own that the clause binds where x has another
    # type, which is a name of the module bound to a lambda or a generator expression that reads x
    # where it runs ("f()" for f = lambda: ..., "g" for g = (... for ...)) that the handler calls
    # or iterates (runs_name), or there a call of such a lambda, or such a generator expression
    # iterated by next(), a for statement or a comprehension; "" if none. A lambda or generator
    # that the handler reaches otherwise (through another name, a container or a function) is not
    # seen, and reads the global (docs/language/compatibility.md)
    held: dict[str, str] = {}
    pending = list(top)
    while len(pending) > 0:
        n = pending.pop()
        if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
            continue
        if n.kind == "assign" and len(n.kids) == 2 and n.kids[0].kind == "name" and runs_late(n.kids[1], x):
            held[n.kids[0].s] = "lambda" if n.kids[1].kind == "lambda" else "gen"
        pending.extend(n.kids)
    body = h.kids[1]
    for v in sorted(held):
        if v != x and runs_name(body, v, held[v] == "gen") and not overwritten(top, h, x, v):
            return v + ("()" if held[v] == "lambda" else "")
    return clause_runs(body, x)


def overwritten(top: list[Node], h: Node, x: str, v: str) -> bool:
    # (clause_reader) is what name v holds where except clause h of module code top runs no
    # lambda or generator expression that reads x: a statement of the block that holds h's try
    # statement, before it, assigns v a value that cannot be such code (kills) or unbinds it
    # (del v), and every binding of v after that one, up to h's try statement and in it, nested
    # anywhere and in whatever form, gives v such a value too (binds_unkilled). Only those
    # statements of the block run between the two, also where the block is a loop's; an
    # assignment in a branch or a loop of its own is not one of the block's
    stmts = try_block(top, h)
    bound: dict[str, bool] = {}
    local_names(top, bound)
    k = -1
    for j in range(len(stmts)):
        if len([kid for kid in stmts[j].kids if kid is h]) > 0:
            k = j
    last = -1
    for j in range(k):
        if kills(stmts[j], x, v, bound):
            last = j
    if last < 0:
        return False
    for j in range(last + 1, k + 1):
        if binds_unkilled(stmts[j], x, v, bound):
            return False
    return True


def try_block(stmts: list[Node], h: Node) -> list[Node]:
    # (overwritten) the statements of the block, in code stmts, that holds the try statement of
    # except clause h, outside defs and classes; [] if none
    for st in stmts:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        if len([kid for kid in st.kids if kid is h]) > 0:
            return stmts
        found = block_holding(st, h)
        if len(found) > 0:
            return found
    return []


def block_holding(n: Node, h: Node) -> list[Node]:
    # (try_block) the block in node n's blocks, and its branches' (except, elif, case), that
    # holds the try statement of h; [] if none
    for kid in n.kids:
        found = try_block(kid.kids, h) if kid.kind == "block" else block_holding(kid, h)
        if len(found) > 0:
            return found
    return []


def kills(st: Node, x: str, v: str, bound: dict[str, bool]) -> bool:
    # (overwritten) does statement st, whatever it holds, give name v a value that reads neither
    # x nor a name that module code binds (bound), which could hold a lambda or a generator that
    # reads x (another name for one, a function that makes one), but only builtins and its own
    # comprehensions' names, or unbind it: an assignment to v or to a tuple or list target that
    # holds v, or a del
    k = st.kind
    names: list[str] = []
    if (k == "assign" and len(st.kids) == 2) or (k == "annassign" and len(st.kids) == 3):
        if st.kids[0].kind == "name" or st.kids[0].kind == "tuple" or st.kids[0].kind == "list":
            names_in(st.kids[0], names)
        return v in names and kill_value(st.kids[len(st.kids) - 1], x, bound)
    if k == "del":
        for t in st.kids:
            if t.kind == "name" or t.kind == "tuple" or t.kind == "list":
                names_in(t, names)
        return v in names
    return False


def kill_value(e: Node, x: str, bound: dict[str, bool]) -> bool:
    # (kills, binds_unkilled) can the value of expression e be no lambda or generator expression
    # that reads x: it reads neither x nor a name that module code binds (bound), which could
    # hold one (another name for one, a function that makes one), but only builtins and its own
    # comprehensions' names
    reads: dict[str, bool] = {}
    free_reads(e, {}, reads)
    return x not in reads and len([r for r in reads if r in bound]) == 0


def binds_unkilled(n: Node, x: str, v: str, bound: dict[str, bool]) -> bool:
    # (overwritten) does code n bind name v to a value that kill_value does not show to be no
    # such code: an assignment (to v or a target that holds it), an annotated assignment, a for
    # statement or a := whose value is not, and any augmented assignment, with ... as, import,
    # except ... as, match capture or type statement of v, or def or class named v; also a := of
    # v anywhere in a function, class or lambda it defines (a default's binds v here). del v is
    # no binding
    k = n.kind
    if k == "def" or k == "class" or k == "subclass" or k == "lambda":
        return n.s == v or (k == "subclass" and len(n.kids) > 0 and n.kids[0].s == v) or walrus_of(n, v)
    one: dict[str, bool] = {}
    if k == "assign" or (k == "annassign" and len(n.kids) == 3) or k == "for":
        for t in n.kids[:-1] if k == "assign" else n.kids[:1]:
            target_names(t, one)
        if v in one and not kill_value(n.kids[1] if k == "for" else n.kids[len(n.kids) - 1], x, bound):
            return True
    elif k == "augassign":
        target_names(n.kids[0], one)
        if v in one:
            return True
    elif k == "with":
        for it in n.kids[:-1]:
            if len(it.kids) == 2:
                item: dict[str, bool] = {}
                target_names(it.kids[1], item)
                if v in item and not kill_value(it.kids[0], x, bound):
                    return True
    elif k == "walrus":
        if n.s == v and not kill_value(n.kids[0], x, bound):
            return True
    elif k == "import":
        if len([a for a in n.kids if a.s == v]) > 0:
            return True
    elif k == "except" or k == "pattern" or k == "typealias":
        if v in n.s.split():
            return True
    for kid in n.kids:
        if binds_unkilled(kid, x, v, bound):
            return True
    return False



def runs_name(n: Node, v: str, gen: bool) -> bool:
    # (clause_reader) does code n run what name v holds, outside the defs, classes and lambdas it
    # defines: a call of v, or, for a generator (gen), v iterated by a for statement or a
    # comprehension, or given to a call as an argument (next(v), list(v), "".join(v))
    k = n.kind
    if k == "def" or k == "class" or k == "subclass" or k == "lambda":
        return False
    if k == "call" and len(n.kids) > 0 and n.kids[0].kind == "name" and n.kids[0].s == v:
        return True
    if gen and k == "call" and len([a for a in n.kids[1:] if a.kind == "name" and a.s == v]) > 0:
        return True
    if gen and (k == "for" or k == "listcomp") and len(n.kids) > 2 and n.kids[1 if k == "for" else 2].kind == "name" and n.kids[1 if k == "for" else 2].s == v:
        return True
    for kid in n.kids:
        if runs_name(kid, v, gen):
            return True
    return False


def clause_runs(n: Node, x: str) -> str:
    # (clause_reader) a call in code n of a lambda that reads x where it runs, or a generator
    # expression that does iterated there: "the lambda" or "the generator expression", else ""
    k = n.kind
    if k == "def" or k == "class" or k == "subclass":
        return ""
    if k == "call" and len(n.kids) > 0 and n.kids[0].kind == "lambda" and runs_late(n.kids[0], x):
        return "the lambda"
    if k == "call" and len(n.kids) > 1 and n.kids[0].kind == "name" and n.kids[0].s == "next" and runs_late(n.kids[1], x):
        return "the generator expression"
    if (k == "for" or k == "listcomp") and len(n.kids) > 2 and runs_late(n.kids[1 if k == "for" else 2], x):
        return "the generator expression"
    for kid in n.kids:
        found = clause_runs(kid, x)
        if found != "":
            return found
    return ""


def lambda_def(n: Node) -> Node:
    # lambda n as the def it is (def <lambda>(params): return body): a new node around n's own
    # parameters and body, so that what is marked on those (Node.chk) is n's
    return mk("def", "<lambda>", n.line, [n.kids[0], mk("noann", "", n.line, []), mk("block", "", n.line, [mk("return", "", n.line, [n.kids[1]])])])


def free_reads(n: Node, bound: dict[str, bool], out: dict[str, bool]) -> None:
    # the names that code n reads where it runs, but those in bound: of the defs and lambdas in it,
    # the names they take from around them (closure_free), and in a comprehension those it does not
    # bind itself; a variable's annotation, which a function never evaluates, is not read
    k = n.kind
    if k == "name":
        if n.s not in bound:
            out[n.s] = True
        return
    if k == "def" or k == "lambda":
        # (its defaults, and a def's annotations and decorators, are evaluated where it is)
        for p in n.kids[0].kids:
            free_reads(p.kids[1], bound, out)
            free_reads(p.kids[0], bound, out)
        for x in n.kids[1:2] + n.kids[3:] if k == "def" else NOKIDS:
            if x.kind == "deco":
                root = x.s[: x.s.find(".")] if "." in x.s else x.s
                if root not in bound:
                    out[root] = True
            free_reads(x, bound, out)
        inner: dict[str, bool] = {}
        closure_free(n if k == "def" else lambda_def(n), inner)
        for nm in inner:
            if nm not in bound:
                out[nm] = True
        return
    if k == "listcomp":
        free_reads(n.kids[2], bound, out)
        own = dict(bound)
        names: list[str] = []
        comp_names(n, names)
        for nm in names:
            own[nm] = True
        for i in range(len(n.kids)):
            if i != 1 and i != 2:
                free_reads(n.kids[i], own, out)
        return
    if k == "annassign":
        for x in n.kids[2:]:
            free_reads(x, bound, out)
        if n.kids[0].kind != "name":
            free_reads(n.kids[0], bound, out)
        return
    if k == "global" or k == "nonlocal" or k == "class" or k == "subclass":
        return
    for kid in n.kids:
        free_reads(kid, bound, out)


def target_unbound(t: Node, names: list[str], bound: list[str]) -> str:
    # the first of names that assigning to target t reads (in an attribute's object, or in a
    # subscript) before a name it binds is bound, or "": bound has the names bound so far, and
    # gets t's own, in the order t assigns them (left to right)
    k = t.kind
    if k == "name":
        bound.append(t.s)
        return ""
    if k == "tuple" or k == "list" or k == "starred":
        for x in t.kids:
            nm = target_unbound(x, names, bound)
            if nm != "":
                return nm
        return ""
    out: dict[str, bool] = {}
    for x in t.kids:
        free_reads(x, {}, out)
    for nm in names:
        if nm in out and nm not in bound:
            return nm
    return ""


def comp_unbound(c: Node, names: list[str]) -> str:
    # why comprehension c, whose variables are names, is not supported, or "": a clause (a
    # condition, a later for clause's iterable, or a for clause's target) reads one of them that
    # only that clause's target or a later one binds, which CPython finds unbound (UnboundLocalError)
    bound: list[str] = []
    nm = target_unbound(c.kids[1], names, bound)
    for x in c.kids[3:] if len(c.kids) > 3 and (c.kids[3].kind == "compfor" or c.kids[3].kind == "compif") else NOKIDS:
        if nm != "":
            break
        out: dict[str, bool] = {}
        free_reads(x.kids[1] if x.kind == "compfor" else x.kids[0], {}, out)
        for v in names:
            if v in out and v not in bound and nm == "":
                nm = v
        if nm == "" and x.kind == "compfor":
            nm = target_unbound(x.kids[0], names, bound)
    return "" if nm == "" else f"'{nm}' is read before the comprehension's for clause that binds it, where CPython raises UnboundLocalError (not supported)"


def comp_shared(c: Node, j: int, out: list[str]) -> None:
    # the names that comprehension c's later for clause c.kids[j] binds into the variable of the
    # latest earlier for clause that binds them too, as CPython's comprehension has one variable of
    # each name: those that a clause between the two (or this one's target) reads once a loop
    # between them has run, where it can see this clause's value. Elsewhere this clause's value
    # can go to a new variable, which may have another type
    mine: list[str] = []
    names_in(c.kids[j].kids[0], mine)
    for nm in mine:
        q = -1  # (2: the first for clause, whose iterable is c.kids[2])
        first: list[str] = []
        names_in(c.kids[1], first)
        if nm in first:
            q = 2
        for i in range(3, j):
            b: list[str] = []
            if c.kids[i].kind == "compfor":
                names_in(c.kids[i].kids[0], b)
            if nm in b:
                q = i
        if q < 0 or nm in out:
            continue
        loop = False
        for i in range(q + 1, j + 1):
            x = c.kids[i]
            rd: dict[str, bool] = {}
            free_reads(x.kids[1] if x.kind == "compfor" else x.kids[0], {}, rd)
            if (loop and nm in rd) or (x.kind == "compfor" and target_unbound(x.kids[0], [nm], []) != ""):
                out.append(nm)
                break
            loop = loop or x.kind == "compfor"


def closure_free(d: Node, out: dict[str, bool]) -> None:
    # the names that def d (also a lambda's, lambda_def) takes from the scopes around it: those it
    # reads and does not bind itself, and those it declares nonlocal (not those it declares global)
    loc: dict[str, bool] = {}
    decl: dict[str, str] = {}
    for p in d.kids[0].kids:
        loc[p.s] = True
    scope_binds(d.kids[2].kids, loc, decl)
    for nm in decl:
        loc[nm] = True
        if decl[nm] == "nonlocal":
            out[nm] = True
    for st in d.kids[2].kids:
        free_reads(st, loc, out)


def nested_defs(n: Node, out: list[Node]) -> None:
    # the defs and lambdas that code n defines itself (not those inside them)
    if n.kind == "def" or n.kind == "lambda":
        out.append(n)
        for p in n.kids[0].kids:
            nested_defs(p.kids[1], out)  # (a lambda among the defaults is defined where n is)
        return
    if n.kind == "class" or n.kind == "subclass":
        return
    for k in n.kids:
        nested_defs(k, out)


def appends_to(st: Node) -> bool:
    # is statement st x = x + e
    if st.kind != "assign" or len(st.kids) != 2 or st.kids[0].kind != "name":
        return False
    v = st.kids[1]
    return v.kind == "binop" and v.s == "+" and v.kids[0].kind == "name" and v.kids[0].s == st.kids[0].s


def str_appends(body: list[Node], out: dict[str, bool]) -> None:
    # the names that the statements of a function's body append to: x += e, x = x + e
    # (Gen.str_append, where x is a str local), also in its blocks (not in its defs and classes):
    # statements alone, which only blocks and except clauses hold, as for globals_in
    for st in body:
        if (st.kind == "augassign" and st.s == "+" and st.kids[0].kind == "name") or appends_to(st):
            out[st.kids[0].s] = True
        elif st.kind != "def" and st.kind != "class" and st.kind != "subclass":
            for kid in st.kids:
                if kid.kind == "block":
                    str_appends(kid.kids, out)
                elif kid.kind == "except":
                    str_appends(kid.kids[1].kids, out)


def lambda_flags(n: Node, inlam: bool, out: dict[str, bool]) -> None:
    # the names that the lambdas in code n read (all its reads, if inlam: n is in one) whose flag is
    # one of the function's (Node.mchk, L: an import in a try statement of it binds them): a lambda
    # reads them where it runs, and so takes their flags' cells. Not those of a def in n, whose
    # imports are its own, but those of its defaults and decorators, which run where it is
    if n.kind == "def" or n.kind == "lambda":
        for p in n.kids[0].kids:
            lambda_flags(p.kids[1], inlam, out)
        for x in n.kids[3:] if n.kind == "def" else n.kids[1:]:
            lambda_flags(x, inlam or n.kind == "lambda", out)
        return
    if inlam and n.mchk.split(";")[0].endswith(" L"):
        out[n.mchk.split(" ")[0]] = True
    for k in n.kids:
        lambda_flags(k, inlam, out)


def nonlocal_decls(n: Node, out: dict[str, bool]) -> None:
    # the names that nonlocal statements in code n declare, also in the defs and lambdas in it
    if n.kind == "nonlocal":
        for x in n.kids:
            out[x.s] = True
    for k in n.kids:
        nonlocal_decls(k, out)


def stack_aliases(n: Node, names: dict[str, bool]) -> bool:
    # adds to names each local that an assignment in code n (not in its defs and lambdas) gives a
    # name of names (y = args), and says whether it added one
    added = False
    if n.kind == "assign" and len(n.kids) == 2 and n.kids[0].kind == "name" and n.kids[1].kind == "name" and n.kids[1].s in names and n.kids[0].s not in names:
        names[n.kids[0].s] = True
        added = True
    if n.kind == "def" or n.kind == "lambda" or n.kind == "class":
        return added
    for k in n.kids:
        if stack_aliases(k, names):
            added = True
    return added


def stack_kept(n: Node, names: list[str]) -> bool:
    # whether code n could keep what a name of names holds where the copy before each statement
    # (Gen.keep_stack) does not look: in a generator (yield, await), a closure (a def, lambda or
    # class that names one, or a generator expression, which reads it as it is iterated, after
    # the statement), a global or nonlocal, or a while loop's test, which runs again after the
    # statements of its body
    k = n.kind
    if k == "yield" or k == "await" or k == "async" or ((k == "for" or k == "with") and n.s == "async"):
        return True
    if k == "def" or k == "lambda" or k == "class" or k == "subclass" or k == "lclass" or k == "global" or k == "nonlocal" or (k == "listcomp" and n.s == "gen"):
        return mentions(n, names)
    if k == "while" and mentions(n.kids[0], names):
        return True
    for c in n.kids:
        if stack_kept(c, names):
            return True
    return False


def key_reads(n: Node, names: dict[str, bool], builtins: dict[str, bool], key: str) -> bool:
    # whether code n uses what a name of names holds, a tuple, only to read it: its items (x[i],
    # for v in x, f(*x), a, b = x), its length or its type (len(x), isinstance(x, C), of builtins:
    # those that the code and its module do not bind); and to assign it to another name of names
    # (y = x: stack_aliases). Such code cannot keep the tuple, nor return it (Gen.stack_key); a
    # def, lambda or generator expression that names it, which could, stack_kept rejects. key is
    # the parameter that holds the tuple where no statement assigns it ("" if one does)
    k = n.kind
    if k == "name":
        return n.s not in names
    if k == "if" and n.kids[0].kind == "call" and len(n.kids[0].kids) == 3 and n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s == "isinstance" and "isinstance" in builtins:
        x = n.kids[0].kids[1]
        c = n.kids[0].kids[2]
        if x.kind == "name" and x.s == key and c.kind == "name" and c.s in builtins and (c.s == "int" or c.s == "float" or c.s == "str" or c.s == "bool"):
            # (if isinstance(key, int): its block runs where key is no tuple, as a template's other
            # specializations take it, and its else block where key is one. Not an alias's: the
            # local may hold another value there)
            return key_reads(n.kids[2], names, builtins, key)
    if k == "call" and len(n.kids) >= 2 and n.kids[0].kind == "name" and n.kids[0].s in builtins and n.kids[1].kind == "name" and n.kids[1].s in names:
        if n.kids[0].s == "len" and len(n.kids) == 2:
            return True
        if n.kids[0].s == "isinstance" and len(n.kids) == 3:
            return key_reads(n.kids[2], names, builtins, key)
    if (k == "index" or k == "starred") and n.kids[0].kind == "name" and n.kids[0].s in names:
        return len([x for x in n.kids[1:] if not key_reads(x, names, builtins, key)]) == 0
    if k == "for":
        return key_target(n.kids[0], names, builtins, key) and (n.kids[1].kind == "name" and n.kids[1].s in names or key_reads(n.kids[1], names, builtins, key)) and len([x for x in n.kids[2:] if not key_reads(x, names, builtins, key)]) == 0
    if k == "assign":
        ts = n.kids[:-1]
        v = n.kids[-1]
        if v.kind == "name" and v.s in names:
            # (y = x, y one of names, or a, b = x)
            return len([t for t in ts if not (t.kind == "name" and t.s in names) and not ((t.kind == "tuple" or t.kind == "list") and key_target(t, names, builtins, key))]) == 0
        return len([t for t in ts if not key_target(t, names, builtins, key)]) == 0 and key_reads(v, names, builtins, key)
    if k == "augassign" or k == "annassign" or k == "del":
        for i in range(len(n.kids)):
            if i == 0 or k == "del":
                if n.kids[i].kind == "name" and n.kids[i].s in names or not key_target(n.kids[i], names, builtins, key):
                    return False  # (x += t reads x first)
            elif not key_reads(n.kids[i], names, builtins, key):
                return False
        return True
    for c in n.kids:
        if not key_reads(c, names, builtins, key):
            return False
    return True


def key_target(t: Node, names: dict[str, bool], builtins: dict[str, bool], key: str) -> bool:
    # key_reads of an assignment's target: a name is assigned, not read; the object and the key
    # of an attribute or item assigned are read (d[x] = v keeps x)
    if t.kind == "name":
        return True
    if t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        return len([c for c in t.kids if not key_target(c, names, builtins, key)]) == 0
    return key_reads(t, names, builtins, key)


def comp_vars(n: Node, out: dict[str, bool]) -> None:
    # the names that the comprehensions in code n bind, their own variables (comp_names), which a
    # function's locals (local_names) leave out
    if n.kind == "listcomp" or n.kind == "asynccomp":
        names: list[str] = []
        comp_names(n, names)
        for nm in names:
            out[nm] = True
    for c in n.kids:
        comp_vars(c, out)


def rebound_after(body: list[Node], d: Node, x: str) -> bool:
    # may a function whose body is body bind its variable x again once def or lambda d, which
    # takes x, has been made in it: by a binding that follows d in the code (or holds it), or one
    # that a loop around both may run again, or by any := of x (one in a comprehension may run
    # again). So too where d is not found in body. Its parameters are bound before any code runs;
    # what the defs, lambdas and classes in it bind is theirs (but their names, which their
    # statements bind)
    for st in body:
        if walrus_of(st, x):
            return True
    lines: list[int] = []
    where: list[list[int]] = []
    at: list[list[int]] = []
    count: list[int] = [0]
    for st in body:
        bind_sites(st, x, d, [], count, lines, where, at)
    if len(at) == 0:
        return True
    for j in range(len(lines)):
        if lines[j] >= d.line or len([lp for lp in where[j] if lp in at[0]]) > 0:
            return True
    return False


def walrus_of(n: Node, x: str) -> bool:
    # does code n hold x := ..., anywhere (in the functions and lambdas it defines too)
    if n.kind == "walrus" and n.s == x:
        return True
    for k in n.kids:
        if walrus_of(k, x):
            return True
    return False


def bind_sites(n: Node, x: str, d: Node, loops: list[int], count: list[int], lines: list[int], where: list[list[int]], at: list[list[int]]) -> None:
    # rebound_after's walk of code n inside loops (their numbers, from count): each statement that
    # binds x (its line, lines, and its loops, where), and where d is (its loops, at)
    if n is d:
        at.append(list(loops))
        if n.kind == "def" and n.s == x:
            lines.append(n.line)
            where.append(list(loops))
        return
    k = n.kind
    if k == "def" or k == "class" or k == "subclass":
        if n.s == x:
            lines.append(n.line)
            where.append(list(loops))
        return
    if k == "lambda":
        return
    inner = loops
    if k == "for" or k == "while" or k == "listcomp" or k == "asynccomp" or k == "setcomp" or k == "dictcomp":
        count[0] += 1
        inner = loops + [count[0]]
    tg: list[Node] = []
    if k == "assign":
        tg = n.kids[:-1]
    elif k == "annassign" or k == "augassign" or k == "for":
        tg = [n.kids[0]]
    elif k == "with":
        tg = [it.kids[1] for it in n.kids[:-1] if len(it.kids) == 2]
    elif k == "del":
        tg = n.kids
    names: list[str] = []
    for t in tg:
        names_in(t, names)
    bound = x in names or (k == "except" and n.s == x) or (k == "import" and len([a for a in n.kids if a.s == x]) > 0)
    found = len(at)
    for kid in n.kids:
        bind_sites(kid, x, d, inner, count, lines, where, at)
    if bound:
        # (a statement that holds d binds x after making it)
        lines.append(d.line if len(at) > found else n.line)
        where.append(list(inner))


# the builtins whose call of a variable's value gives what CPython's gives of the variable's own
# type, of a type that does not depend on what a test narrowed it to (stale_contexts): a test
# of it, its text, its length; and the calls an f-string's !r, !s and !a fields make
STALE_CALLS: list[str] = ["isinstance", "callable", "len", "str", "repr", "print", "bool", "__pys_repr", "__pys_str", "__pys_ascii"]
STALE_ARITH: list[str] = ["+", "-", "*", "/", "//", "%", "**"]


def stale_contexts(body: list[Node], names: dict[str, bool], nodes: list[Node], modes: list[str]) -> None:
    # the reads of names (a closure's variables whose test a yield or call may make stale) in
    # code body, but in the functions, lambdas and classes it defines, with what reads each
    # (nodes, modes): "test" a truth test of it, "cmp:OPS" a comparison, "call:F" builtin F's
    # positional argument, "fstr" an f-string's field, "arith" an operand of arithmetic, "index"
    # a subscript's object, "iter" what a loop iterates, "attr:A" the object of attribute A that
    # is read, "meth:A" that is called, "store:A" that is assigned, "istore" a subscript's object that is assigned or
    # deleted (a read's first entry is its mode). Where one gives what CPython gives of the
    # variable's own type, of the same type as the narrowed read's, a stale read is of that own
    # type; elsewhere it is tested again (variables.py's cell_stale)
    for st in body:
        stale_walk(st, names, nodes, modes)


def stale_mark(e: Node, mode: str, names: dict[str, bool], nodes: list[Node], modes: list[str]) -> None:
    if e.kind == "name" and e.s in names:
        nodes.append(e)
        modes.append(mode)


def stale_test(e: Node, names: dict[str, bool], nodes: list[Node], modes: list[str]) -> None:
    # e, a truth test: a name, or not, and and or of such tests
    if e.kind == "unary" and e.s == "not":
        stale_test(e.kids[0], names, nodes, modes)
    elif e.kind == "boolop":
        for x in e.kids:
            stale_test(x, names, nodes, modes)
    else:
        stale_mark(e, "test", names, nodes, modes)


def stale_walk(n: Node, names: dict[str, bool], nodes: list[Node], modes: list[str]) -> None:
    k = n.kind
    if k == "def" or k == "class" or k == "subclass" or k == "lambda":
        return
    if k == "assign" or k == "annassign" or k == "augassign" or k == "del":
        for x in n.kids[:-1] if k == "assign" else n.kids if k == "del" else n.kids[:1]:
            if x.kind == "attr" and len(x.kids) == 1:
                stale_mark(x.kids[0], ("attr:" if k == "augassign" else "store:") + x.s, names, nodes, modes)
            elif x.kind == "index" or x.kind == "slice":
                stale_mark(x.kids[0], "istore", names, nodes, modes)
    if k == "call" and len(n.kids) > 0 and n.kids[0].kind == "attr" and len(n.kids[0].kids) == 1:
        stale_mark(n.kids[0].kids[0], "meth:" + n.kids[0].s, names, nodes, modes)
    if (k == "if" or k == "while" or k == "assert" or k == "compif" or k == "ifexp") and len(n.kids) > 0:
        stale_test(n.kids[0], names, nodes, modes)
    elif k == "unary" and n.s == "not":
        stale_test(n.kids[0], names, nodes, modes)
    elif k == "cmp":
        for x in n.kids:
            stale_mark(x, "cmp:" + n.s, names, nodes, modes)
    elif k == "call" and len(n.kids) > 1 and n.kids[0].kind == "name" and n.kids[0].s in STALE_CALLS:
        for x in n.kids[1:2] if n.kids[0].s == "isinstance" or n.kids[0].s == "callable" else n.kids[1:]:
            stale_mark(x, "call:" + n.kids[0].s, names, nodes, modes)
    elif k == "fmt" and len(n.kids) == 2 and n.kids[1].kind == "str" and n.kids[1].s == "":
        stale_mark(n.kids[0], "fstr", names, nodes, modes)
    elif (k == "binop" and n.s in STALE_ARITH) or (k == "unary" and (n.s == "-" or n.s == "+")):
        for x in n.kids:
            stale_mark(x, "arith", names, nodes, modes)
    elif k == "index" and len(n.kids) > 0:
        stale_mark(n.kids[0], "index", names, nodes, modes)
    elif k == "for" and len(n.kids) > 1:
        stale_mark(n.kids[1], "iter", names, nodes, modes)
    elif (k == "listcomp" or k == "asynccomp") and len(n.kids) > 2:
        stale_mark(n.kids[2], "iter", names, nodes, modes)
    elif k == "compfor" and len(n.kids) > 1:
        stale_mark(n.kids[1], "iter", names, nodes, modes)
    elif k == "attr" and len(n.kids) == 1:
        stale_mark(n.kids[0], "attr:" + n.s, names, nodes, modes)
    for x in n.kids:
        stale_walk(x, names, nodes, modes)


def binds_count(e: Node, v: str) -> int:
    # how many for clauses and := in code e bind v: a for statement's target, a comprehension's
    # or a compfor loop's, each of which may give the name another type
    n = 1 if e.kind == "walrus" and e.s == v else 0
    t = e.kids[0] if e.kind == "for" or e.kind == "compfor" else e.kids[1] if e.kind == "listcomp" or e.kind == "asynccomp" else None
    if t is not None:
        names: list[str] = []
        names_in(t, names)
        n += len([nm for nm in names if nm == v])
    for k in e.kids:
        n += binds_count(k, v)
    return n


def walrus_sources(e: Node, x: str, out: dict[str, bool], inner: bool = False) -> bool:
    # the variables v of each x := v in e (out), but x itself. False where one binds x to
    # another kind of value, or is in a comprehension, a generator expression or a lambda in e
    # (inner), whose own variables v may name
    ok = True
    if e.kind == "walrus" and e.s == x:
        v = e.kids[0]
        if v.kind != "name" or inner:
            ok = False
        elif v.s != x:
            out[v.s] = True
    deeper = inner or e.kind == "listcomp" or e.kind == "asynccomp" or e.kind == "lambda"
    for k in e.kids:
        ok = walrus_sources(k, x, out, deeper) and ok
    return ok


def chk_names(n: Node, out: dict[str, bool]) -> None:
    # the names of the reads in code n (not in the defs and lambdas in it) that Flow marked
    # (Node.chk): they may find their variable unassigned (in a type alias's value, those that
    # Loader.reads marked: its attributes of modules, see Gen.ann_reads)
    if n.kind == "name" and n.chk:
        out[n.s] = True
    if n.kind == "def" or n.kind == "lambda":
        return
    for k in n.kids:
        chk_names(k, out)


def local_names(body: list[Node], out: dict[str, bool]) -> None:
    # a function's locals: the names it assigns, deletes or defines (a def or class, which is an
    # error where it is compiled, as bound_in()'s are), but not a qualified name (M$x), which an
    # assignment to a module's attribute (M.x = ...) or a global M declares makes
    asg: dict[str, bool] = {}
    collect(body, asg)
    deleted(body, asg, True)
    for st in body:
        bound_in(st, asg)
    for nm in asg:
        if "$" not in nm:
            out[nm] = True


def import_reads(n: Node, sure: dict[str, bool], out: dict[str, bool], user: dict[str, bool], closed: dict[str, bool]) -> None:
    # the names that code n of a function reads where no import in it has surely bound them yet
    # (sure: those an import before n has bound, to which n adds those it surely binds: in both
    # branches of an if, in a with block, not in a loop), those that the defs and generator
    # expressions in it read there (closed), and those its imports of Python modules bind (user)
    if n.kind == "global":
        return  # (it names them, but reads none)
    if n.kind == "name" and n.s not in sure:
        out[n.s] = True
    if n.kind == "def":
        # Named closures do not capture import binding flags. An enclosing import they read
        # must have surely run before their definition; otherwise reject that enclosing
        # function rather than compile an unbound read as an imported value.
        free: dict[str, bool] = {}
        closure_free(n, free)
        for nm in free:
            if nm not in sure:
                closed[nm] = True
        for p in n.kids[0].kids:
            import_reads(p.kids[1], sure, out, user, closed)  # (its defaults run where it is)
        for d in n.kids[3:]:
            # (and its decorators: a dotted name, or a call of one)
            root = d.s[: d.s.find(".")] if "." in d.s else d.s
            if d.s != "async" and root not in sure:
                out[root] = True
            import_reads(d, sure, out, user, closed)
    if n.kind == "lambda":
        # A lambda reads the names around it where it runs, checking the binding flags of the
        # imports that bind them (Gen.lambda_flags): one that no import has surely bound where it
        # is defined is the function's early read (as is one its defaults read)
        for p in n.kids[0].kids:
            import_reads(p.kids[1], sure, out, user, closed)
        lfree: dict[str, bool] = {}
        closure_free(lambda_def(n), lfree)
        for nm in lfree:
            if nm not in sure:
                out[nm] = True
        return
    if n.kind == "listcomp" and n.s == "gen":
        # A generator expression checks no binding flag where it runs: what it reads where an
        # import may not have run yet is rejected, as for a def
        gnames: dict[str, bool] = {}
        read_names(n, gnames)
        for nm in gnames:
            if nm not in sure:
                closed[nm] = True
        return
    for a in n.kids if n.kind == "import" else NOKIDS:
        sure[a.s] = True
        if n.s.startswith("from.") or not (builtin_import(n, a) or a.kids[1].s == "typing_extensions"):
            user[a.s] = True
    if n.kind == "if":
        import_reads(n.kids[0], sure, out, user, closed)
        then = dict(sure)
        import_reads(n.kids[1], then, out, user, closed)
        import_reads(n.kids[2], sure, out, user, closed)
        gone: list[str] = []
        for nm in sure:
            if nm not in then:
                gone.append(nm)
        for nm in gone:
            del sure[nm]
        if n.kids[0].kind == "True":
            for nm in then:
                sure[nm] = True
        return
    for k in n.kids if n.kind != "def" and n.kind != "class" and n.kind != "subclass" and n.kind != "lambda" else NOKIDS:
        import_reads(k, dict(sure) if k.kind == "block" and n.kind != "with" else sure, out, user, closed)
    first = n.kids[0].kids[0] if n.kind == "try" and len(n.kids[0].kids) > 0 else n
    for a in first.kids if first.kind == "import" else NOKIDS:
        # try: import m as x / ... (or from m import x): after the statement, x is bound unless the
        # import raised, which a read of it checks as it runs (Loader.fragile, Gen.modchk)
        sure[a.s] = True


def globals_in(body: list[Node], out: dict[str, bool]) -> None:
    # the names the global statements of a function's body declare (not those of the defs and
    # classes in it, scopes of their own)
    for st in body:
        if st.kind == "global":
            for nm in st.kids:
                out[nm.s] = True
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        for kid in st.kids:
            if kid.kind == "block":
                globals_in(kid.kids, out)
            elif kid.kind == "except":
                globals_in(kid.kids[1].kids, out)


def globals_deep(body: list[Node], out: dict[str, bool]) -> None:
    # (globals_in, also in the defs inside: each may rebind a name of the module)
    for st in body:
        if st.kind == "global":
            for nm in st.kids:
                out[nm.s] = True
        for kid in st.kids:
            if kid.kind == "block":
                globals_deep(kid.kids, out)
            elif kid.kind == "except":
                globals_deep(kid.kids[1].kids, out)


def global_assigns(body: list[Node], out: dict[str, bool], imports: bool = False) -> None:
    # the names of the module that a function's body assigns (also by an import, with imports),
    # declared global, also those the defs inside it assign so (each a scope of its own: its own
    # global statements decide)
    decl: dict[str, bool] = {}
    asg: dict[str, bool] = {}
    globals_in(body, decl)
    if imports:
        binds(body, asg, True)
    else:
        collect(body, asg)
    for nm in decl:
        if nm in asg:
            out[nm] = True
    inner: list[Node] = []
    for st in body:
        nested_defs(st, inner)
    for d in inner:
        if d.kind == "def":
            global_assigns(d.kids[2].kids, out, imports)


def global_line(body: list[Node], nm: str) -> int:
    # the line of the first statement that assigns nm as a global in a function's body, or else in
    # a def inside it that declares nm global itself (each a scope of its own, as global_assigns
    # finds them), or -1
    decl: dict[str, bool] = {}
    globals_in(body, decl)
    ln = bind_line(body, nm) if nm in decl else -1
    if ln >= 0:
        return ln
    inner: list[Node] = []
    for st in body:
        nested_defs(st, inner)
    for d in inner:
        ln = global_line(d.kids[2].kids, nm) if d.kind == "def" else -1
        if ln >= 0:
            return ln
    return -1


def fn_globals(n: Node, out: dict[str, bool]) -> None:
    # the names of the module that the functions code n defines anywhere (in its blocks, classes
    # and functions too) assign, also by an import, declared global (global_assigns())
    if n.kind == "def":
        global_assigns(n.kids[2].kids, out, True)
    for k in n.kids:
        fn_globals(k, out)


def scope_globals(body: list[Node], out: dict[str, int]) -> None:
    # the names that the global statements of a scope (body: its statements) declare, not those of
    # the functions and classes it defines, each with the line of its first global statement
    for st in body:
        if st.kind == "global":
            for nm in st.kids:
                if nm.s not in out:
                    out[nm.s] = st.line
        elif st.kind != "def" and st.kind != "class" and st.kind != "subclass":
            for kid in st.kids:
                if kid.kind == "block":
                    scope_globals(kid.kids, out)
                elif kid.kind == "except":
                    scope_globals(kid.kids[1].kids, out)


def stmt_binds(st: Node, name: str) -> bool:
    # does statement st itself (not the blocks it holds) bind variable name
    k = st.kind
    names: list[str] = []
    if k == "assign":
        for t in st.kids[:-1]:
            names_in(t, names)
    elif k == "annassign" or k == "augassign" or k == "for":
        names_in(st.kids[0], names)
    elif k == "with":
        for it in st.kids[:-1]:
            if len(it.kids) == 2:
                names_in(it.kids[1], names)
    if name in names:
        return True
    w: dict[str, bool] = {}
    stmt_walrus(st, w)
    return name in w


def only_none(body: list[Node], name: str) -> bool:
    # do the statements in body (into blocks, not into defs and classes) bind variable name only
    # to None, by name = None
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        if stmt_binds(st, name) and not (st.kind == "assign" and nonexpr(st.kids[-1]) and assigns(st, name)):
            return False  # (also a, name = None, None)
        for a in st.kids if st.kind == "import" else NOKIDS:
            if a.s == name:
                return False  # (import m as name, which stmt_binds() leaves out)
        for kid in st.kids:
            if kid.kind == "block" and not only_none(kid.kids, name):
                return False
            if kid.kind == "except" and not only_none(kid.kids[1].kids, name):
                return False
    return True


def bind_count(body: list[Node], name: str) -> int:
    # how many statements in body (into blocks, not into defs and classes) bind variable name:
    # an assignment counts once, another binding (a for loop's, an import's, an except clause's,
    # a def's) twice
    n = 0
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            n += 2 if st.s == name else 0
            continue
        if stmt_binds(st, name):
            n += 1 if st.kind == "assign" else 2
        if has_kind(st, "walrus"):
            n += 2
        for a in st.kids if st.kind == "import" else NOKIDS:
            n += 2 if a.s == name else 0
        for kid in st.kids:
            if kid.kind == "block":
                n += bind_count(kid.kids, name)
            if kid.kind == "except":
                n += (2 if kid.s == name else 0) + bind_count(kid.kids[1].kids, name)
    return n


def nonexpr(e: Node) -> bool:
    # is e None, or a conditional expression of None in both arms
    return e.kind == "None" or (e.kind == "ifexp" and nonexpr(e.kids[1]) and nonexpr(e.kids[2]))


def binds_other(body: list[Node], name: str) -> bool:
    # does code body bind name other than as an except clause's name (not in the functions and
    # classes it defines)
    for st in body:
        if stmt_binds(st, name) or ((st.kind == "def" or st.kind == "class" or st.kind == "subclass") and st.s == name):
            return True
        for a in st.kids if st.kind == "import" else NOKIDS:
            if a.s == name:
                return True
        for k in st.kids if st.kind != "def" and st.kind != "class" and st.kind != "subclass" else NOKIDS:
            if (k.kind == "block" and binds_other(k.kids, name)) or (k.kind == "except" and binds_other(k.kids[1].kids, name)):
                return True
    return False


def other_bindings(body: list[Node], out: dict[str, bool]) -> None:
    # All names binds_other would find, in one walk. Handler targets themselves do not
    # enter this set; assignments in their bodies do. Keep the same scope boundaries
    # and expression bindings, including defaults/decorators of nested definitions.
    for st in body:
        if st.kind == "compfor":
            stmt_walrus(st, out)  # targets also counts a comprehension's private target
        else:
            targets(st, out)
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            out[st.s] = True
            continue
        for a in st.kids if st.kind == "import" else NOKIDS:
            out[a.s] = True
        for k in st.kids:
            if k.kind == "block":
                other_bindings(k.kids, out)
            elif k.kind == "except":
                other_bindings(k.kids[1].kids, out)


def has_finally(body: list[Node]) -> bool:
    # does code body hold a try statement with a finally block (not in the functions and classes it defines)
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        for k in st.kids:
            if (k.kind == "block" and ((st.kind == "try" and k.s != "else" and k is not st.kids[0]) or has_finally(k.kids))) or (k.kind == "except" and has_finally(k.kids[1].kids)):
                return True
    return False


def binds_as(body: list[Node], name: str) -> bool:
    # does an except clause in code body bind name (not in the functions and classes it defines)
    for st in body:
        for k in st.kids if st.kind != "def" and st.kind != "class" and st.kind != "subclass" else NOKIDS:
            if (k.kind == "block" and binds_as(k.kids, name)) or (k.kind == "except" and (k.s == name or binds_as(k.kids[1].kids, name))):
                return True
    return False


def assigns(st: Node, name: str) -> bool:
    # is name a target of assignment st itself (not inside a tuple)
    for t in st.kids[:-1]:
        if t.kind == "name" and t.s == name:
            return True
    return False


def typed_default(body: list[Node], d: Node, ret: bool) -> bool:
    # is d the default value of a get() or setdefault() call that a statement in body (into blocks)
    # returns (ret: the function returns a list or dict) or assigns to an annotated variable, so
    # that the type expected there types it (see fill)
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        v = st.kids[-1] if len(st.kids) > 0 else st
        if ((st.kind == "return" and ret) or (st.kind == "annassign" and len(st.kids) == 3)) and v.kind == "call" and len(v.kids) == 3 and v.kids[2] is d:
            return v.kids[0].kind == "attr" and (v.kids[0].s == "get" or v.kids[0].s == "setdefault")
        for kid in st.kids:
            if kid.kind == "block" and typed_default(kid.kids, d, ret):
                return True
            if kid.kind == "except" and typed_default(kid.kids[1].kids, d, ret):
                return True
    return False


def aliases(n: Node, name: str) -> bool:
    # does n (outside its return statements: the callers are told, see guessed) give the container
    # that variable name holds to another variable, container, field or function, which could fill
    # it: x = name, [name], f(name), a or name; not print(name), len(name), sorted(name), for x in name
    if n.kind == "return" or n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return False
    for i in range(len(n.kids)):
        kid = n.kids[i]
        if kid.kind == "name" and kid.s == name:
            if given(n, i):
                return True
        elif aliases(kid, name):
            return True
    return False


def given(n: Node, i: int) -> bool:
    # does n give the value of its operand n.kids[i] to something that keeps or fills it: the
    # value assigned, an argument (but of the builtins NOREF), a keyword argument, an item of a
    # display, an operand of and or or, an arm of a conditional expression (see aliases)
    if (n.kind == "assign" or n.kind == "annassign") and i == len(n.kids) - 1 and i > 0:
        return True
    if n.kind == "call" and i > 0 and not (n.kids[0].kind == "name" and n.kids[0].s in NOREF):
        return True
    return n.kind in "kw list tuple dict boolop".split() or (n.kind == "ifexp" and i > 0)


def number_kinds(row: Node) -> str:
    # the kinds of the items of list display row, if each is an int or float literal (a sign
    # before one too): "int", "float", "int float" (in that order) or "" for none; else "-"
    ints = False
    floats = False
    for e in row.kids:
        v = e.kids[0] if e.kind == "unary" and (e.s == "-" or e.s == "+") and len(e.kids) == 1 else e
        if v.kind == "int":
            ints = True
        elif v.kind == "float":
            floats = True
        else:
            return "-"
    return " ".join([k for k, has in [("int", ints), ("float", floats)] if has])


def number_rows(items: list[Node]) -> bool:
    # are items list displays of int and float literals (number_kinds), the first of ints alone
    # or of floats alone, and a later one with the other kind: rows that a display typed by its
    # first item rejects (the later row's item is not of the first's type), which their union
    # holds (expressions.py's list and dict displays)
    if len(items) < 2 or items[0].kind != "list":
        return False
    first = number_kinds(items[0])
    if first != "int" and first != "float":
        return False
    other = False
    for x in items[1:]:
        k = number_kinds(x) if x.kind == "list" else "-"
        if k == "-":
            return False
        other = other or (k != "" and k != first)
    return other


def fresh_container(v: Node) -> bool:
    # is v a new list, dict or set of its own: a display, a comprehension, or list(), dict() or
    # set() without arguments
    if v.kind == "list" or v.kind == "dict" or v.kind == "set" or v.kind == "listcomp" or v.kind == "dictcomp" or v.kind == "setcomp":
        return True
    return v.kind == "call" and len(v.kids) == 1 and v.kids[0].kind == "name" and v.kids[0].s in ["list", "dict", "set"]


# builtins whose result is never an argument given to them (a number, a str, a bool, or a new
# container): what may_be takes a call of to give back no container it reads
FRESH_CALLS: list[str] = ["len", "sum", "sorted", "list", "tuple", "set", "frozenset", "str", "repr", "any", "all", "float", "int", "bool", "abs", "round"]


def may_be(n: Node, name: str) -> bool:
    # may the value of expression n be the container that variable name holds (not an item of
    # it, a copy or a number computed from it): the name itself, an arm of a conditional or of
    # and/or, an assignment expression's value, or what may hold it (a display holding it, a
    # comprehension that reads it)
    # or return it (a call of a function that is given it, but of FRESH_CALLS, min() or max() of
    # one iterable, and the container's own methods)
    k = n.kind
    if k == "name":
        return n.s == name
    if k == "ifexp":
        return may_be(n.kids[1], name) or may_be(n.kids[2], name)
    if k == "boolop":
        return len([x for x in n.kids if may_be(x, name)]) > 0
    if k == "walrus":
        return may_be(n.kids[0], name)
    if k == "tuple" or k == "list" or k == "set" or k == "dict":
        return len([x for x in n.kids if may_be(x, name)]) > 0  # (a display that holds it)
    if k == "binop" or k == "unary" or k == "cmp" or k == "fstr":
        return False  # (a new value: a list's + and * make a new list)
    if (k == "index" or k == "slice" or k == "attr") and n.kids[0].kind == "name" and n.kids[0].s == name:
        return False  # (an item, a slice's new list or an attribute of the container)
    if k == "call" and n.kids[0].kind == "name" and (n.kids[0].s in FRESH_CALLS or ((n.kids[0].s == "min" or n.kids[0].s == "max") and len([a for a in n.kids[1:] if a.kind != "kw"]) == 1)):
        return False
    if k == "call" and n.kids[0].kind == "attr" and n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s == name:
        return False  # (no list or dict method returns its object)
    return mentions(n, [name])


def gives_back(n: Node, name: str) -> bool:
    # does a return or yield in n (not of a function, class or lambda that n defines) give back
    # the container that variable name holds (may_be): what code outside the function would
    # then hold too
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return False
    if n.kind == "return" or n.kind == "yield":
        return len([x for x in n.kids if may_be(x, name)]) > 0
    for k in n.kids:
        if gives_back(k, name):
            return True
    return False


def own_container(body: list[Node], name: str, extend: bool = False) -> bool:
    # does each statement of body (into its blocks) that binds variable name assign it, alone, a
    # new container (fresh_container), and none give it away (aliases) or read it in a function,
    # class or lambda it defines: so that an annotation of its binding types the one container
    # it holds, which nothing else holds. With extend, name += [...] (a list display) binds it
    # too: it extends the list in place
    for st in body:
        if def_reads(st, name) or aliases(st, name):
            return False
        if stmt_binds(st, name):
            single = (st.kind == "assign" and len(st.kids) == 2) or (st.kind == "annassign" and len(st.kids) == 3)
            grows = extend and st.kind == "augassign" and st.s == "+" and st.kids[0].kind == "name" and st.kids[1].kind == "list"
            if not grows and not (single and st.kids[0].kind == "name" and fresh_container(st.kids[-1])):
                return False
        for kid in st.kids:
            if kid.kind == "block" and not own_container(kid.kids, name, extend):
                return False
            if kid.kind == "except" and not own_container(kid.kids[1].kids, name, extend):
                return False
    return True


def def_reads(n: Node, name: str) -> bool:
    # does a function, class or lambda in n (n too) read variable name
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return mentions(n, [name])
    for k in n.kids:
        if def_reads(k, name):
            return True
    return False


def own_field(n: Node, field: str) -> bool:
    # does each store to an attribute named field in n (of any object) assign it, alone, a new
    # container (fresh_container), and no read of one give the container away (given): so that
    # an annotation of the field's store types the one container it holds
    k = n.kind
    if k == "assign" or k == "annassign" or k == "augassign":
        tgts = n.kids[:-1] if k == "assign" else n.kids[:1]
        for t in tgts:
            if attr_target(t, field):
                single = (k == "assign" and len(n.kids) == 2) or (k == "annassign" and len(n.kids) == 3)
                if not (single and t.kind == "attr" and fresh_container(n.kids[-1])):
                    return False
    for i in range(len(n.kids)):
        kid = n.kids[i]
        if kid.kind == "attr" and kid.s == field and given(n, i):
            return False
        if not own_field(kid, field):
            return False
    return True


def attr_target(t: Node, field: str) -> bool:
    # does assignment target t store an attribute named field (not an item of one)
    if t.kind == "attr":
        return t.s == field
    if t.kind == "tuple" or t.kind == "list":
        for x in t.kids:
            if attr_target(x, field):
                return True
    return t.kind == "starred" and attr_target(t.kids[0], field)


def inert_table(n: Node, calls: list[str], spelled: dict[str, int], out: dict[str, str]) -> None:
    # for each variable n reads, outside the functions, classes and lambdas it defines: out gets
    # "x" where a read of it is not one whose result leaves what its empty container would hold
    # unread (see inert_kind), else the kinds of the empty displays ("list", "dict") that == or
    # != compares it with, space-separated, or "". A name that a function, class or lambda n
    # defines reads (as its own, or as a closure's) is "x". spelled: spell_counts of the body
    for i in range(len(n.kids)):
        k = n.kids[i]
        if k.kind == "name":
            v = inert_kind(n, i, calls, spelled)
            had = out.get(k.s, "")
            if v == "x" or had == "x":
                out[k.s] = "x"
            elif v != "" and v not in had.split():
                out[k.s] = (had + " " + v).strip()
            else:
                out[k.s] = had
        elif k.kind == "def" or k.kind == "class" or k.kind == "subclass" or k.kind == "lambda":
            seen: dict[str, bool] = {}
            name_nodes(k, seen)
            for s in seen:
                out[s] = "x"
        else:
            inert_table(k, calls, spelled, out)


def inert_kind(p: Node, i: int, calls: list[str], spelled: dict[str, int]) -> str:
    # inert_table's verdict on the read p.kids[i] of a variable: "" where it is a target (the
    # binding of its empty container, only_empties), an argument of one of the builtins calls
    # (print's, or the one of len, str, repr and bool), a truth test (if, while, a conditional
    # expression's test, assert, not), is or is not None, or the iterable of a for loop whose
    # variable nothing else spells; "list" or "dict" where == or != compares it with that empty
    # display; else "x"
    k = p.kind
    if (k == "assign" or k == "annassign") and i < len(p.kids) - 1:
        return ""
    if k == "call" and i > 0 and p.kids[0].kind == "name" and p.kids[0].s in calls and (p.kids[0].s == "print" or len(p.kids) == 2):
        return ""
    if (k == "if" or k == "while" or k == "ifexp" or k == "assert") and i == 0:
        return ""
    if k == "unary" and p.s == "not":
        return ""
    if k == "cmp" and len(p.kids) == 2 and "," not in p.s:
        o = p.kids[1 - i]
        if (p.s == "==" or p.s == "!=") and (o.kind == "list" or o.kind == "dict") and len(o.kids) == 0:
            return o.kind
        if (p.s == "is" or p.s == "is not") and o.kind == "None":
            return ""
    if k == "for" and i == 1 and p.kids[0].kind == "name" and spelled.get(p.kids[0].s, 0) == 1:
        return ""
    return "x"


def spell_counts(n: Node, out: dict[str, int]) -> None:
    # how many nodes of n spell each name, as templates.name_uses counts them: reads, bindings,
    # parameters, keyword arguments, strings and decorators, not attributes
    if n.kind != "attr":
        out[n.s] = out.get(n.s, 0) + 1
        first = n.s.split(".")[0]
        if n.kind == "deco" and first != n.s:
            out[first] = out.get(first, 0) + 1
    for k in n.kids:
        spell_counts(k, out)


def shows_items(n: Node, name: str) -> bool:
    # does n (outside the functions and classes it defines) assign variable name, or fill the
    # container it holds: name[k] = v, name[a:b] = xs, name += xs, name.append(v), insert,
    # extend, setdefault, get, and a set's add and update
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return False
    if stmt_binds(n, name):
        return True
    if n.kind == "assign":
        for t in n.kids[:-1]:
            if (t.kind == "index" or t.kind == "slice") and t.kids[0].kind == "name" and t.kids[0].s == name:
                return True
    if n.kind == "call" and n.kids[0].kind == "attr" and n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s == name:
        if n.kids[0].s in "append insert extend setdefault get add update".split():
            return True
    for k in n.kids:
        if shows_items(k, name):
            return True
    return False


# Lazy numeric field locals (Gen.lazy_fields): a local x that reads a plain numeric field,
# x = o.f, may share the field's object without a box until identity is observed.


def lazy_sites(body: list[Node], reads: list[Node], wbs: list[Node]) -> None:
    # the statements x = o.f (reads) and o.f = x (write-backs) of names x and o, in body and
    # the blocks of its if and while statements, not those of for, with and try statements or
    # of the functions and classes it defines
    for st in body:
        if st.kind == "assign" and len(st.kids) == 2:
            t = st.kids[0]
            v = st.kids[1]
            if t.kind == "name" and v.kind == "attr" and len(v.kids) == 1 and v.kids[0].kind == "name":
                reads.append(st)
            elif t.kind == "attr" and len(t.kids) == 1 and t.kids[0].kind == "name" and v.kind == "name":
                wbs.append(st)
        elif st.kind == "if" or st.kind == "while":
            for kid in st.kids[1:]:
                if kid.kind == "block":
                    lazy_sites(kid.kids, reads, wbs)


def name_bits(n: Node, bits: dict[str, int]) -> int:
    # the bits of the names of bits that code n mentions anywhere, read or bound
    m = 0
    pending = [n]
    while len(pending) > 0:
        x = pending.pop()
        if x.kind == "name" and x.s in bits:
            m = m | bits[x.s]
        pending.extend(x.kids)
    return m


def lazy_targets(t: Node, bits: dict[str, int], acc: list[int]) -> None:
    # an assignment target's bits: acc[0] those it binds, acc[1] those its other parts read
    if t.kind == "name":
        if t.s in bits:
            acc[0] = acc[0] | bits[t.s]
    elif t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        for k in t.kids:
            lazy_targets(k, bits, acc)
    else:
        acc[1] = acc[1] | name_bits(t, bits)


def lazy_block(body: list[Node], bits: dict[str, int], out: int, brk: int, cont: int, lines: dict[int, list[Node]], masks: dict[int, list[int]], record: bool) -> int:
    # the bits of the names live where body starts: read before they are assigned again on some
    # path, out after body, brk at a break and cont at a continue (of the innermost loop). With
    # record, each statement's own (lazy_stmt) are kept by its line: lines and masks
    live = out
    i = len(body) - 1
    while i >= 0:
        live = lazy_stmt(body[i], bits, live, brk, cont, lines, masks, record)
        i -= 1
    return live


def lazy_stmt(n: Node, bits: dict[str, int], out: int, brk: int, cont: int, lines: dict[int, list[Node]], masks: dict[int, list[int]], record: bool) -> int:
    # lazy_block for statement n. Assignments, if and while statements, returns, raises, breaks
    # and continues are followed; any other statement keeps every name it mentions live, and
    # every name live after it or where a break or continue in it goes. Recorded for n: the
    # names live where it starts, then those live after it (masks[line][2j], [2j + 1])
    k = n.kind
    live = 0
    if k == "block":
        live = lazy_block(n.kids, bits, out, brk, cont, lines, masks, record)
    elif (k == "assign" and len(n.kids) >= 2) or (k == "annassign" and len(n.kids) == 3):
        acc = [0, 0]
        for t in n.kids[:-1] if k == "assign" else [n.kids[0]]:
            lazy_targets(t, bits, acc)
        live = name_bits(n.kids[-1], bits) | acc[1] | (out & ~acc[0])
    elif k == "if" and len(n.kids) == 3:
        live = name_bits(n.kids[0], bits) | lazy_stmt(n.kids[1], bits, out, brk, cont, lines, masks, record) | lazy_stmt(n.kids[2], bits, out, brk, cont, lines, masks, record)
    elif k == "while" and (len(n.kids) == 2 or len(n.kids) == 3):
        after = out
        if len(n.kids) == 3:
            after = lazy_stmt(n.kids[2], bits, out, brk, cont, lines, masks, record)  # (else: where the test fails)
        test = name_bits(n.kids[0], bits)
        head = test | after
        while True:
            again = test | after | lazy_stmt(n.kids[1], bits, head, out, head, lines, masks, False)
            if again == head:
                break
            head = again
        if record:
            lazy_stmt(n.kids[1], bits, head, out, head, lines, masks, True)
        live = head
    elif k == "return" or k == "raise":
        live = name_bits(n, bits)
    elif k == "break":
        live = brk
    elif k == "continue":
        live = cont
    elif k == "pass":
        live = out
    else:
        live = out | name_bits(n, bits) | brk | cont
    if record:
        if n.line not in lines:
            lines[n.line] = []
            masks[n.line] = []
        lines[n.line].append(n)
        masks[n.line].append(live)
        masks[n.line].append(out)
    return live


# Identity liveness (Gen.id_live): where an int or float local's object may still be observed,
# as itself, by a later read, before the local is assigned again: passed to code, stored,
# returned, compared with is, or copied into a local where it may be. Reads that only compute
# with its number (an operand of arithmetic or of a comparison of numbers, an index or slice
# bound of a bytes, str or list, a truth test) observe nothing. ty types the names that matter,
# from their bindings alone: "x" an int or float local or parameter, or one that holds a bytes,
# str, list[int] or list[float]; "o.f" a plain field (read without code: Gen.plain_field) of a
# parameter o; "len()" where len is the builtin.

ID_ARITH = ["+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"]
ID_FRESH = ["+", "-"]  # (an int's or float's sum or difference is never an operand's object)
ID_CMP = ["==", "!=", "<", "<=", ">", ">="]
ID_SEQ = ["bytes", "str", "list[int]", "list[float]"]


def id_seq(e: Node, ty: dict[str, str]) -> str:
    # the type of e, where it is a name or plain field that holds a bytes, str or list of numbers
    t = ""
    if e.kind == "name":
        t = ty.get(e.s, "")
    elif e.kind == "attr" and len(e.kids) == 1 and e.kids[0].kind == "name":
        t = ty.get(e.kids[0].s + "." + e.s, "")
    return t if t in ID_SEQ else ""


def id_num(e: Node, ty: dict[str, str]) -> bool:
    # is e an int or float whose evaluation runs no code of the program
    k = e.kind
    if k == "int" or k == "float":
        return True
    if k == "name":
        return ty.get(e.s, "") in ["int", "float"]
    if k == "attr":
        return len(e.kids) == 1 and e.kids[0].kind == "name" and ty.get(e.kids[0].s + "." + e.s, "") in ["int", "float"]
    if k == "binop":
        return e.s in ID_ARITH and id_num(e.kids[0], ty) and id_num(e.kids[1], ty)
    if k == "unary":
        return (e.s == "-" or e.s == "+" or e.s == "~") and id_num(e.kids[0], ty)
    if k == "index":
        t = id_seq(e.kids[0], ty)
        return len(e.kids) == 2 and (t == "bytes" or t == "list[int]" or t == "list[float]") and id_num(e.kids[1], ty)
    if k == "call":
        return "len()" in ty and len(e.kids) == 2 and e.kids[0].kind == "name" and e.kids[0].s == "len" and id_seq(e.kids[1], ty) != ""
    if k == "ifexp":
        return id_num(e.kids[1], ty) and id_num(e.kids[2], ty)
    return False


def id_cmp(e: Node, ty: dict[str, str]) -> bool:
    # is e a comparison of numbers (id_num): a bool, which runs no code
    return e.kind == "cmp" and all(op in ID_CMP for op in e.s.split(",")) and all(id_num(x, ty) for x in e.kids)


def id_bool(e: Node, ty: dict[str, str]) -> bool:
    # does the truth of e's value run no code
    k = e.kind
    if k == "True" or k == "False" or (k == "unary" and e.s == "not"):
        return True
    if k == "boolop":
        return all(id_bool(x, ty) for x in e.kids)
    return id_cmp(e, ty) or id_num(e, ty)


def id_expr(e: Node, bits: dict[str, int], ty: dict[str, str], acc: list[int]) -> None:
    # adds to acc[0] the bits of the locals whose objects evaluating e may observe, and to acc[1]
    # those whose object e's value may be. Unknown code observes every local it names
    k = e.kind
    sub = [0, 0]
    if k == "name":
        if e.s in bits:
            acc[1] = acc[1] | bits[e.s]
        return
    if k in ["int", "float", "str", "bytes", "True", "False", "None", "ellipsis", "omit"]:
        return
    if k == "attr" and len(e.kids) == 1 and e.kids[0].kind == "name" and (e.kids[0].s + "." + e.s) in ty:
        return  # (a plain field's object)
    if (k == "binop" and e.s in ID_ARITH and id_num(e.kids[0], ty) and id_num(e.kids[1], ty)) or (k == "unary" and e.s in ["-", "+", "~"] and id_num(e.kids[0], ty)):
        for x in e.kids:
            id_expr(x, bits, ty, sub)
        acc[0] = acc[0] | sub[0]
        if not ((k == "binop" and e.s in ID_FRESH) or (k == "unary" and e.s == "-")):
            acc[1] = acc[1] | sub[1]  # (x % m, x << 0, +x may be x itself)
        return
    if id_cmp(e, ty) or (k == "index" and len(e.kids) == 2 and id_seq(e.kids[0], ty) != "" and id_num(e.kids[1], ty)) or (k == "slice" and id_seq(e.kids[0], ty) != "" and all(x.kind == "omit" or id_num(x, ty) for x in e.kids[1:])) or (k == "call" and id_num(e, ty)):
        for x in e.kids:
            id_expr(x, bits, ty, sub)
        acc[0] = acc[0] | sub[0]  # (a bool, an item, a new sequence or a length)
        return
    if (k == "unary" and e.s == "not") or k == "boolop" or k == "ifexp":
        for j in range(len(e.kids)):
            x = e.kids[j]
            part = [0, 0]
            id_expr(x, bits, ty, part)
            tested = k != "ifexp" or j == 0
            acc[0] = acc[0] | part[0] | (part[1] if tested and not id_bool(x, ty) else 0)
            if k == "boolop" or (k == "ifexp" and j > 0):
                acc[1] = acc[1] | part[1]  # (and/or give an operand, a conditional a branch)
        return
    if k == "attr" and len(e.kids) == 1:
        id_expr(e.kids[0], bits, ty, sub)
        acc[0] = acc[0] | sub[0] | sub[1]
        acc[1] = acc[1] | sub[1]  # (an attribute's code sees its object, and may give it)
        return
    if k == "call" and all(a.kind != "starred" and a.kind != "dstar" for a in e.kids[1:]):
        for a in e.kids:
            id_expr(a.kids[0] if a.kind == "kw" and len(a.kids) == 1 else a, bits, ty, sub)
        acc[0] = acc[0] | sub[0] | sub[1]
        acc[1] = acc[1] | sub[1]  # (code sees its arguments, and may return one)
        return
    m = name_bits(e, bits)
    acc[0] = acc[0] | m
    acc[1] = acc[1] | m


def id_test(e: Node, bits: dict[str, int], ty: dict[str, str]) -> int:
    # the bits of the locals whose objects evaluating e and testing its truth may observe
    acc = [0, 0]
    id_expr(e, bits, ty, acc)
    return acc[0] | (0 if id_bool(e, ty) else acc[1])


def id_block(body: list[Node], bits: dict[str, int], ty: dict[str, str], out: int, brk: int, cont: int, lines: dict[int, list[Node]], masks: dict[int, list[int]], record: bool) -> int:
    # the bits of the locals whose objects may be observed (id_expr) after body starts, before
    # they are assigned again: lazy_block's liveness of objects, not of names
    live = out
    i = len(body) - 1
    while i >= 0:
        live = id_stmt(body[i], bits, ty, live, brk, cont, lines, masks, record)
        i -= 1
    return live


def id_stmt(n: Node, bits: dict[str, int], ty: dict[str, str], out: int, brk: int, cont: int, lines: dict[int, list[Node]], masks: dict[int, list[int]], record: bool) -> int:
    # id_block for statement n, followed as lazy_stmt follows it. A copy x = e observes e's
    # locals only where x's object may be observed after it; a local's x += e computes a new
    # number. Recorded for n: masks[line][2j], [2j + 1] as lazy_stmt's
    k = n.kind
    live = 0
    acc = [0, 0]
    if k == "block":
        live = id_block(n.kids, bits, ty, out, brk, cont, lines, masks, record)
    elif (k == "assign" and len(n.kids) >= 2) or (k == "annassign" and len(n.kids) == 3):
        id_expr(n.kids[-1], bits, ty, acc)
        t = n.kids[0]
        if (k == "annassign" or len(n.kids) == 2) and t.kind == "name" and t.s in bits:
            b = bits[t.s]
            live = (out & ~b) | acc[0] | (acc[1] if (out & b) != 0 else 0)
        else:
            kill = [0, 0]
            for tg in n.kids[:-1] if k == "assign" else [t]:
                lazy_targets(tg, bits, kill)
            live = (out & ~kill[0]) | kill[1] | acc[0] | acc[1]
    elif k == "augassign" and len(n.kids) == 2 and n.s in ID_ARITH and id_num(n.kids[0], ty) and id_num(n.kids[1], ty):
        t = n.kids[0]
        id_expr(n.kids[1], bits, ty, acc)
        if t.kind == "name" and t.s in bits:
            b = bits[t.s]
            live = (out & ~b) | acc[0]
            if n.s not in ID_FRESH and (out & b) != 0:
                live = live | acc[1] | b  # (x %= m may keep x's object, x |= y take y's)
        else:
            live = out | acc[0] | (acc[1] if n.s not in ID_FRESH else 0) | name_bits(t, bits)
    elif k == "expr" and len(n.kids) == 1:
        id_expr(n.kids[0], bits, ty, acc)
        live = out | acc[0]
    elif k == "if" and len(n.kids) == 3:
        live = id_test(n.kids[0], bits, ty) | id_stmt(n.kids[1], bits, ty, out, brk, cont, lines, masks, record) | id_stmt(n.kids[2], bits, ty, out, brk, cont, lines, masks, record)
    elif k == "while" and (len(n.kids) == 2 or len(n.kids) == 3):
        after = out
        if len(n.kids) == 3:
            after = id_stmt(n.kids[2], bits, ty, out, brk, cont, lines, masks, record)  # (else: where the test fails)
        test = id_test(n.kids[0], bits, ty)
        head = test | after
        while True:
            again = test | after | id_stmt(n.kids[1], bits, ty, head, out, head, lines, masks, False)
            if again == head:
                break
            head = again
        if record:
            id_stmt(n.kids[1], bits, ty, head, out, head, lines, masks, True)
        live = head
    elif k == "return":
        for x in n.kids:
            id_expr(x, bits, ty, acc)
        live = acc[0] | acc[1]
    elif k == "raise":
        live = name_bits(n, bits)
    elif k == "break":
        live = brk
    elif k == "continue":
        live = cont
    elif k == "pass":
        live = out
    else:
        live = out | name_bits(n, bits) | brk | cont
    if record:
        if n.line not in lines:
            lines[n.line] = []
            masks[n.line] = []
        lines[n.line].append(n)
        masks[n.line].append(live)
        masks[n.line].append(out)
    return live
