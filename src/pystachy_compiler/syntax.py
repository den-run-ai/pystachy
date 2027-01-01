"""Syntax component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.diagnostics import MAXNEST, TOODEEP, fail


class Node:
    # (its fields in this order: the words first, then the bools, which share the last word, so
    # that each node is 88 bytes, not 104, of which every collection scans each word: #1181)
    def __init__(self, kind: str, s: str, line: int, kids: list[Node] | None = None):
        self.kind = kind
        self.s = s
        # a private def's or nested class's source name, before its binding is mangled; on a
        # generator expression, "async" where its first for clause is async (its s is "gen")
        self.pyname = ""
        self.tpsource = ""  # a def/class's type-parameter spellings, when lexical mangling changes them
        self.line = line
        self.kids: list[Node] = kids if kids is not None else []  # (mk's: no list made to replace)
        # An import binding that may be unbound: "<its flag> <name> <L (a local) or G>" (see
        # Loader.import_binds); G may carry an attribute read in a handler hiding that import.
        # E reads the exception instead. M checks a source module attribute and I a from-import of it.
        # Then, ";"-separated, "<submodule> <name> A" for each submodule that
        # an import in a try statement runs which the read takes as its package's attribute
        # (Loader.trysubs); else "". On an except node, the flag of a module
        # import that the clause unbinds on exit (Loader.qstmts).
        self.mchk = ""
        # a read of class C.N that the program writes as C.N (Loader.nested_ref): C, which CPython
        # reads first, so that the read is checked as one of C (Gen.fl_expr); else ""
        self.outer = ""
        self.depth = 1  # levels of nodes from this one down, as mk counted them
        self.memo = 0  # where Gen.dmemo remembers facts of this node for its statement, + 1 (Gen.dyn_memo)
        self.chk = False  # a variable read that may find the variable unassigned
        self.made = False  # a name the compiler makes (a comprehension's variable or f-string helper)
        # a read of a variable of the function around an inlined generator expression, from that
        # expression's own scope (gen_listcomp): where it is unbound, CPython's NameError for a
        # free variable rather than UnboundLocalError
        self.free = False
        # a tuple display that the source writes (the parser's, not one the compiler makes):
        # CPython's compiler makes one of literals a constant of its module (Gen.tuple_const)
        self.src = False


# an empty list of nodes for a for loop to run over where a node has no kids to visit (for k in
# n.kids if ... else NOKIDS), which no code changes: n.kids[:0] made a list at every visit. It is
# also the kids of every node of a kind in LEAVES that mk or clone makes without kids (about half
# of a program's nodes), which keep no list each that every collection marks (#1181): no code
# grows such a node's kids in place (add_kid gives it a list of its own), and the pipeline checks
# that NOKIDS stays empty, as it checks the lists all IR ops start with (ir.NONUMS)
NOKIDS: list[Node] = []
# the kinds of nodes that have no kids where the parser makes them: names and constants, and the
# placeholders of a missing annotation or operand
LEAVES: dict[str, bool] = {"name": True, "str": True, "int": True, "float": True, "None": True, "True": True,
                           "False": True, "ellipsis": True, "noann": True, "omit": True}


# What a compilation writes into the syntax tree its loader built. Past the loader and the parser,
# code writes a node it did not make only through put_kids, put_kid, add_kid, put_kind, put_s,
# put_chk, put_mchk and put_memo (tools/check_node_writes.py). While WRITING[0], each logs the value
# it replaces, and undo_writes restores them, last first: the driver gives an inference attempt
# after the first the tree as its loader built it, without parsing the program again.
W_KIDS = 0  # n.kids replaced: old is the list it held
W_KID = 1  # list old[i] replaced: was is the node it held
W_ADDED = 2  # nodes added to list old, which held i
W_KIND = 3
W_S = 4
W_CHK = 5  # i: 1 where it was set
W_MCHK = 6
W_MEMO = 7


class Write:
    def __init__(self, what: int, n: Node, old: list[Node], was: Node, s: str, i: int) -> None:
        self.what = what
        self.n = n
        self.old = old
        self.was = was
        self.s = s
        self.i = i


WRITING: list[bool] = [False]
WRITES: list[Write] = []
# the attempt's lowering released the bodies of the tree its loader built (pipeline.release_bodies):
# no attempt after it may start from that tree, which the driver loads again
RELEASED: list[bool] = [False]
NOWRITE = Node("", "", 0, [])  # (a Write's node where it records none)


def put_kids(n: Node, kids: list[Node]) -> None:
    if WRITING[0]:
        WRITES.append(Write(W_KIDS, n, n.kids, NOWRITE, "", 0))
    n.kids = kids


def put_kid(n: Node, i: int, k: Node) -> None:
    # n.kids[i] = k, i from the end where it is negative
    at = i + len(n.kids) if i < 0 else i
    if WRITING[0]:
        WRITES.append(Write(W_KID, NOWRITE, n.kids, n.kids[at], "", at))
    n.kids[at] = k


def add_kid(n: Node, k: Node) -> None:
    if n.kids is NOKIDS:
        put_kids(n, [k])  # (a leaf's shared empty list, which no node grows)
        return
    if WRITING[0]:
        WRITES.append(Write(W_ADDED, NOWRITE, n.kids, NOWRITE, "", len(n.kids)))
    n.kids.append(k)


def put_kind(n: Node, kind: str) -> None:
    if WRITING[0]:
        WRITES.append(Write(W_KIND, n, NOKIDS, NOWRITE, n.kind, 0))
    n.kind = kind


def put_s(n: Node, s: str) -> None:
    if WRITING[0]:
        WRITES.append(Write(W_S, n, NOKIDS, NOWRITE, n.s, 0))
    n.s = s


def put_chk(n: Node, chk: bool) -> None:
    if WRITING[0]:
        WRITES.append(Write(W_CHK, n, NOKIDS, NOWRITE, "", 1 if n.chk else 0))
    n.chk = chk


def put_mchk(n: Node, mchk: str) -> None:
    if WRITING[0]:
        WRITES.append(Write(W_MCHK, n, NOKIDS, NOWRITE, n.mchk, 0))
    n.mchk = mchk


def put_memo(n: Node, memo: int) -> None:
    if WRITING[0]:
        WRITES.append(Write(W_MEMO, n, NOKIDS, NOWRITE, "", n.memo))
    n.memo = memo


def undo_writes() -> None:
    # the tree as its loader built it, before the writes WRITES logged
    undo_writes_to(0)


def undo_writes_to(mark: int) -> None:
    # the tree as it was before the writes WRITES logged from mark on (Gen.tried_back: those of
    # a function body compiled again)
    j = len(WRITES) - 1
    while j >= mark:
        w = WRITES[j]
        if w.what == W_KIDS:
            w.n.kids = w.old
        elif w.what == W_KID:
            w.old[w.i] = w.was
        elif w.what == W_ADDED:
            while len(w.old) > w.i:
                w.old.pop()
        elif w.what == W_KIND:
            w.n.kind = w.s
        elif w.what == W_S:
            w.n.s = w.s
        elif w.what == W_CHK:
            w.n.chk = w.i == 1
        elif w.what == W_MCHK:
            w.n.mchk = w.s
        else:
            w.n.memo = w.i
        j -= 1
    while len(WRITES) > mark:
        WRITES.pop()


def private_name(name: str, cls: str, only: list[str]) -> str:
    # CPython's lexical mangling. A generic class's header mangles only its type parameters;
    # other scopes pass no restriction. Dotted import paths and dunders keep their spelling.
    if cls == "" or not name.startswith("__") or name.endswith("__") or "." in name or (len(only) > 0 and name not in only):
        return name
    prefix = cls.lstrip("_")
    return "_" + prefix + name if prefix != "" else name


# One str object for each spelling that syntax trees and IR instructions keep (shared): the parser
# and the code generator make most of them anew (slices of the source, types and names built by
# concatenation), and a self-compilation keeps about a million at once, for a few tens of thousands
# of spellings, which every collection marks (#1181). The compiler never compares two of them by
# identity, so which object holds a spelling changes no output.
SHARED: dict[str, str] = {}


def shared(s: str) -> str:
    return SHARED.setdefault(s, s)


def mk(kind: str, s: str, line: int, kids: list[Node]) -> Node:
    n = Node(kind, shared(s), line, kids if len(kids) > 0 or kind not in LEAVES else NOKIDS)
    for k in kids:
        if k.depth >= n.depth:
            n.depth = k.depth + 1
    d = n
    while n.depth > MAXNEST and len(d.kids) > 0:
        # a chain such as a + b + ..., which the parser builds without recursing: the error is on the
        # line of its deepest node
        for k in d.kids:
            if k.depth == d.depth - 1:
                d = k
                break
    if n.depth > MAXNEST:
        fail(TOODEEP, d.line)
    return n


def made_var(name: str, line: int) -> Node:
    # the variable of a comprehension the compiler makes of a call (sum(), print(*xs), ...),
    # which iterates its iterable once: one the program writes takes iter() of an iterator
    # object again, as CPython 3.13's does (Gen.listcomp)
    n = mk("name", name, line, [])
    n.made = True
    return n


def mentions(n: Node, names: list[str]) -> bool:
    # does expression n use one of names
    if n.kind == "name" and n.s in names:
        return True
    for k in n.kids:
        if mentions(k, names):
            return True
    return False


def flat_del(n: Node, out: list[Node]) -> None:
    if n.kind == "tuple" or n.kind == "list":
        for k in n.kids:
            flat_del(k, out)
    else:
        out.append(n)


def as_target(n: Node) -> Node:
    # [a, b] = ... and for [a, b] in ...: a list display as a target unpacks like a tuple
    if n.kind == "list" or n.kind == "tuple":
        n.kind = "tuple"
        for k in n.kids:
            as_target(k)
    elif n.kind == "starred":
        as_target(n.kids[0])  # (a, *[b, c] = ...)
    return n


# @dataclass's options that Pystachy supports, and their defaults
DCOPTS: dict[str, bool] = {"init": True, "repr": True, "eq": True, "order": False, "unsafe_hash": False, "frozen": False,
                           "match_args": True, "kw_only": False}


def dc_args(d: Node) -> str:
    # the arguments of a @dataclass(...) decorator d: the options it turns on ("kw_only",
    # "frozen", "order", "unsafe_hash") or off ("no-init", "no-repr", "no-eq", "no-match_args"),
    # each a word; "!" and the error for any other
    on: dict[str, bool] = {}
    if len(d.kids) > 0 and d.kids[0].kind != "call":
        return "!@dataclass(...) with arguments is not supported"
    for a in d.kids[0].kids[1:] if len(d.kids) > 0 else []:
        if a.kind != "kw" or a.s not in DCOPTS:
            return "!@dataclass(" + (a.s + "=..." if a.kind == "kw" else "...") + ") is not supported: its supported arguments are " + ", ".join([k + "=" for k in DCOPTS])
        if a.kids[0].kind != "True" and a.kids[0].kind != "False":
            return f"!@dataclass({a.s}=...) needs True or False"
        on[a.s] = a.kids[0].kind == "True"
    r: list[str] = []
    for k in DCOPTS:
        if k in on and on[k] != DCOPTS[k]:
            r.append(k if on[k] else "no-" + k)
    return " ".join(r)


def name_targets(t: Node) -> bool:
    # whether the targets of a tuple assignment are only plain names, whose stores run no code
    # (a nested tuple target may: its item's __iter__ or __next__)
    for k in t.kids:
        if k.kind != "name":
            return False
    return True


def starred_target(t: Node) -> bool:
    # is t a tuple or list target with a starred item (a, *b = ...)
    return t.kind == "tuple" and len([k for k in t.kids if k.kind == "starred"]) > 0


# CPython's name for an expression in its "cannot assign to" errors (_PyPegen_get_expr_name)
EXPRNAMES: dict[str, str] = {
    "attr": "attribute", "index": "subscript", "slice": "subscript", "starred": "starred", "name": "name", "list": "list",
    "tuple": "tuple", "lambda": "lambda", "call": "function call", "binop": "expression", "unary": "expression",
    "boolop": "expression", "yield": "yield expression", "await": "await expression", "setcomp": "set comprehension",
    "dictcomp": "dict comprehension", "dict": "dict literal", "dictstar": "dict literal", "set": "set display",
    "fstr": "f-string expression", "str": "literal", "int": "literal", "float": "literal", "complex": "literal",
    "bytes": "literal", "None": "None", "True": "True", "False": "False", "ellipsis": "ellipsis", "cmp": "comparison",
    "ifexp": "conditional expression", "walrus": "named expression",
}


def expr_name(n: Node) -> str:
    if n.kind == "listcomp" or n.kind == "asynccomp":
        return "generator expression" if n.s == "gen" else "list comprehension"
    return EXPRNAMES.get(n.kind, "expression")


def start(n: Node) -> int:
    # the line expression n starts on (an operator, call, attribute or subscript node has its
    # operator's line)
    k = n.kind
    if k == "binop" or k == "boolop" or k == "cmp" or k == "call" or k == "attr" or k == "index" or k == "slice":
        return start(n.kids[0])
    if k == "ifexp":
        return start(n.kids[1])
    return n.line


def bad_target(n: Node, delete: bool, out: list[Node]) -> None:
    # the first part of target n that cannot be assigned to (or deleted), as CPython's parser finds it
    k = n.kind
    if len(out) > 0:
        return
    if k == "tuple" or k == "list":
        for x in n.kids:
            bad_target(x, delete, out)
    elif k == "starred" and not delete:
        bad_target(n.kids[0], delete, out)
    elif k != "name" and k != "attr" and k != "index" and k != "slice":
        out.append(n)


STARTS: dict[str, bool] = {}
for _k in "id int float str fstr rfstr bytes complex ... ( [ { - + ~ not None True False lambda yield await".split():
    STARTS[_k] = True
CMPOPS: dict[str, bool] = {"<": True, ">": True, "==": True, ">=": True, "<=": True, "!=": True, "in": True}
LAMBDAS: list[int] = [0]  # the lambdas parsed so far (see Parser.test1)
AUGOPS: dict[str, bool] = {}
for _k in "+= -= *= /= //= %= **= &= |= ^= <<= >>= @=".split():
    AUGOPS[_k] = True
BINOPS: list[list[str]] = [["|"], ["^"], ["&"], ["<<", ">>"], ["+", "-"], ["*", "/", "//", "%", "@"]]


def names_in(t: Node, out: list[str]) -> None:
    # the names target t binds: a name, or those of a tuple, list or starred target
    if t.kind == "name":
        out.append(t.s)
    elif t.kind == "tuple" or t.kind == "list" or t.kind == "starred":
        for k in t.kids:
            names_in(k, out)

def comp_names(c: Node, out: list[str]) -> None:
    # the names comprehension c binds, its own variables: those of its for clauses' targets
    names_in(c.kids[1], out)
    for x in c.kids[3:]:
        if x.kind == "compfor":
            names_in(x.kids[0], out)

def async_genexp(n: Node) -> bool:
    # is n an asynchronous generator expression: one with an async for clause, or an await
    # outside its first iterable (which the code around it evaluates)
    if n.s != "gen" or (n.kind != "listcomp" and n.kind != "asynccomp"):
        return False
    if n.kind == "asynccomp":
        return True
    for j in range(len(n.kids)):
        if j != 2 and has_kind(n.kids[j], "await"):
            return True
    return False


def has_kind(n: Node, kind: str) -> bool:
    # does n hold a node of kind (outside the functions, classes and lambdas it defines)
    if n.kind == kind:
        return True
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return False
    for k in n.kids:
        if has_kind(k, kind):
            return True
    return False


def has_value_return(n: Node) -> bool:
    # Explicit None and bare returns keep ordinary void functions eager. Nested
    # functions' returns do not determine the enclosing function's signature.
    if n.kind == "return":
        return len(n.kids) > 0 and n.kids[0].kind != "None"
    if n.kind in ["def", "class", "subclass", "lambda"]:
        return False
    for k in n.kids:
        if has_value_return(k):
            return True
    return False


def other_return(n: Node) -> bool:
    # does n return a value other than iter(x) or reversed(x) (outside the functions, classes and
    # lambdas it defines): an __iter__ annotated -> Iterator[T] that does returns its iterator
    # object, as an unannotated one does, rather than the list iter(x) steps through, or the new
    # list of reversed(x)'s items (Gen.iter_ret)
    if n.kind == "return":
        e = n.kids[0] if len(n.kids) > 0 else n
        return e.kind != "return" and e.kind != "None" and not (e.kind == "call" and e.kids[0].kind == "name" and (e.kids[0].s == "iter" or e.kids[0].s == "reversed") and len(e.kids) == 2)
    if n.kind in ["def", "class", "subclass", "lambda"]:
        return False
    for k in n.kids:
        if other_return(k):
            return True
    return False
