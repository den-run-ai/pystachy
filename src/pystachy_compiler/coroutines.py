"""Coroutines component of the self-hosting Pystachy compiler.

An async def compiles as a generator function does (generators.py): an LLVM switched-resume
coroutine whose call makes a coroutine object, of type coro[None,None,R], and runs none of its
body. Its awaits are its only suspension points. await delegates to an awaitable as yield from
delegates to a generator (PEP 380, PEP 492): the code that runs this coroutine (send(), throw(),
close()) runs the awaitable, what is thrown into this coroutine is thrown into it, closing this
coroutine closes it, and what it returns, read from its promise, is the await's value. The
awaitables are coroutine objects and objects whose __await__ is a generator method. What a
coroutine yields to the code that runs it, and what that sends, are None: the awaitables yield
None (a bare yield in __await__), and send() sends None. See docs/internals.md#coroutines.
"""
from __future__ import annotations
from src.pystachy_compiler.diagnostics import int_program
from src.pystachy_compiler.generators import binds
from src.pystachy_compiler.ir import Val
from src.pystachy_compiler.symbols import FnInfo
from src.pystachy_compiler.names import short
from src.pystachy_compiler.specs import BIG, EXCEPTIONS, GENCLEAN, GENDONE, GENEXC, GENSTATE
from src.pystachy_compiler.syntax import Node, has_kind, mk
from src.pystachy_compiler.utils import cret, fbits, is_const, gelem, gsend, is_coro, is_dict, is_gen, is_list, is_opt, is_set, is_tuple, is_vtuple, tname, typestr, unopt

# CPython 3.13's messages
REUSED = "cannot reuse already awaited coroutine"
AWAITED = "coroutine is being awaited already"


def is_async(d: Node) -> bool:
    # is def d an async def: the parser keeps the async keyword as its first decorator, a "deco"
    # node "async" with no kids (the def's own decorators follow it)
    return d.kind == "def" and len(d.kids) > 3 and d.kids[3].kind == "deco" and d.kids[3].s == "async" and len(d.kids[3].kids) == 0


def has_async(n: Node) -> bool:
    # does code n define an async def: a program that does runs its coroutines with send() and
    # throw(), so its generators keep what those need (Gen.gproto), which also tells a coroutine
    # that has not started (GENNEW) from one suspended where it awaits
    if is_async(n):
        return True
    for k in n.kids:
        if has_async(k):
            return True
    return False


def awaits_in(body: list[Node], kind: str) -> bool:
    # does one of these statements await inside a statement of this kind (with): its unwind
    # actions are set aside while the coroutine is suspended there (FnInfo.gwith)
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass" or st.kind == "lambda":
            continue
        if st.kind == kind and has_kind(st.kids[-1], "await"):
            return True
        for k in st.kids:
            if (k.kind == "block" and awaits_in(k.kids, kind)) or (k.kind == "except" and awaits_in(k.kids[1].kids, kind)):
                return True
    return False


def gen_coro_type(self, r: str) -> str:
    # the type of the coroutine objects that return r: coro[None,None,R], shown as typing's
    # Coroutine[None, None, R] (what they yield to the code that runs them, and what that sends
    # them, are None)
    return self.ctype("coro", ["None", "None", r])


def gen_coro_declare(self, f: FnInfo, d: Node) -> str:
    # async def f (def d), whose own body does not yield: its coroutine type coro[None,None,R]
    # (ret), R its return annotation (gret), or "" (ret "" too) for its returns to decide, as a
    # template whose first call compiles it. What closing it while it is suspended may run
    # (gclose, gwith, gtry). The error where Pystachy does not compile it, else ""
    f.gen = True
    f.aio = True
    body = d.kids[2].kids
    f.gwith = awaits_in(body, "with")
    f.gtry = False
    for st in body:
        f.gtry = f.gtry or has_kind(st, "try")
    f.gclose = has_kind(d.kids[2], "await") or f.gwith or f.gtry
    f.gsend = "None"
    if d.kids[1].kind == "noann":
        f.generic = True
        f.gret = ""
        f.gretinfer = True
        f.ret = ""
        return ""
    why = self.ann_problem(d.kids[1], True)
    if why != "":
        return f"{short(d.s)}() is not supported: return annotation: {why}"
    f.gret = self.typeof(d.kids[1])
    f.gretinfer = False
    f.ret = self.coro_type(f.gret)
    return ""


def gen_coro_settle(self, f: FnInfo) -> None:
    # async def f, being compiled, once a return has decided what it returns (gret): the type
    # of its coroutines, which its calls compiled from now on make
    if f.gret != "":
        f.ret = self.coro_type(f.gret)


def gen_await_value(self, n: Node, want: str) -> Val:
    # await x (n) in the async def being compiled: x's value is an awaitable (a coroutine, or an
    # object whose __await__ is a generator method), which this coroutine runs until it returns;
    # the value it returns is the await's (PEP 492). Anything else raises CPython's TypeError here
    f = self.curfn
    if not f.aio and f.name.startswith("<genexpr>"):
        self.err("an await in a generator expression (an asynchronous generator expression) is not supported yet: use a list comprehension, [await ... for ...]")
    if not f.aio:
        self.err("'await' outside async function")
    x = n.kids[0]
    self.gencall = ""
    v = self.expr(x, "")
    callee = self.gencallf if self.gencall != "" and v.v == self.gencall else None
    self.gencall = ""
    t = v.t
    nomsg = "TypeError: object NoneType can't be used in 'await' expression"
    if is_opt(t) and (is_coro(unopt(t)) or unopt(t) in self.classes):
        v = self.unwrap(v, nomsg)  # (a coroutine or an object that may be None)
        t = v.t
    elif t in self.classes:
        self.notnone(v, nomsg)
    if is_coro(t):
        return self.await_handle(v, cret(t), callee)
    if t in self.classes:
        return self.await_object(v, want)
    if t == "dyn":
        self.err("await of an Any value is not supported: annotate what it holds (a coroutine, or an object whose __await__ is a generator method)")
    if not plain_awaited(t):
        self.err(f"await of a value of {typestr(t)} is not supported: await a coroutine, or an object whose __await__ is a generator method")
    self.raise_("TypeError", self.sconst(f"object {tname(t)} can't be used in 'await' expression"))
    return self.await_dead(want)


def plain_awaited(t: str) -> bool:
    # is t a type of builtin values, none awaitable, whose objects' type name tname gives (for
    # CPython's TypeError as await finds one): no union, Any or exception, whose name is the
    # value's own
    return t in ["int", "float", "bool", "str", "bytes", "None", BIG] or "?" not in t and (is_list(t) or is_dict(t) or is_set(t) or is_tuple(t) or is_vtuple(t) or is_gen(t))


def gen_await_object(self, v: Val, want: str) -> Val:
    # await of v, an object of a class of the program: its __await__(), a generator method, is
    # run as await runs a coroutine; its value is what that generator returns
    t = v.t
    for k in self.classes:
        if k != t and self.derives(k, t) and "__await__" in self.classes[k].methods and self.classes[k].methods["__await__"].cls == k:
            self.err(f"await of a {short(t)} object is not supported where a class derived from it, {short(k)}, defines its own __await__: await an object whose class is known")
    if "__await__" not in self.classes[t].methods:
        self.raise_("TypeError", self.sconst(f"object {tname(t)} can't be used in 'await' expression"))
        return self.await_dead(want)
    line = self.line
    self.gencall = ""
    it = self.expr(mk("call", "", line, [mk("attr", "__await__", line, [self.vnode(v)])]), "")
    own = self.gencallf if self.gencall != "" and it.v == self.gencall else None
    self.gencall = ""
    if is_coro(it.t):
        # (a coroutine, which __await__ may not return: PEP 492)
        self.raise_("TypeError", self.sconst("__await__() returned a coroutine"))
        return self.await_dead(want)
    if is_gen(it.t) and own is not None:
        if gsend(it.t) != "None":
            self.err(f"await of a {short(t)} object, whose __await__ takes {typestr(gsend(it.t))} from send(), is not supported: a coroutine is sent None")
        if gelem(it.t) != "None":
            self.err(f"await of a {short(t)} object, whose __await__ yields {typestr(gelem(it.t))}, is not supported: Pystachy's coroutines yield None to the code that runs them (a bare yield); keep the value elsewhere")
        r = own.gret if own.gret != "" else "None"
        return self.await_handle(it, r, own)
    if it.t in ["int", "float", "bool", "str", "bytes", "None"] or it.t in self.classes and not self.is_iterator(it.t):
        self.raise_("TypeError", self.sconst(f"__await__() returned non-iterator of type '{tname(it.t)}'"))
        return self.await_dead(want)
    self.err(f"await of a {short(t)} object is supported where its __await__ is a generator method (one that yields), not where it returns {typestr(it.t)}")
    return self.await_dead(want)


def gen_await_dead(self, want: str) -> Val:
    # the value of an await whose awaitable raised TypeError: the code after it is not reached
    t = want if want != "" and "?" not in want else "None"
    return Val("undef" if t == BIG else "0" if t == "int" else fbits("0.0") if t == "float" else "false" if t == "bool" else "null", t)


def gen_await_handle(self, h: Val, r: str, callee: FnInfo | None) -> Val:
    # await of coroutine (or __await__'s generator) h, which returns r: this coroutine runs it
    # until it returns, suspending (yielding None to the code that runs this one) where it
    # suspends, and passing on what is thrown into this one (throw()) or closing it (close()),
    # as PEP 380's yield from does. A coroutine made elsewhere (no callee: no call here made it)
    # may have finished, or be suspended where it awaits something else: CPython's RuntimeErrors.
    # One a call here made is destroyed once it returns, so that LLVM may put its frame in this one's
    if callee is None and is_coro(h.t):
        p0 = self.gen_promise(h)
        s0 = self.mload("int", self.maddr("int", p0, str(GENSTATE)))
        self.guard(self.num_cmp("==", Val(s0, "int"), Val(str(GENDONE), "int")).v, "RuntimeError: " + REUSED)
        # (suspended where it awaits: 0, or GENCLEAN where closing it runs code of its)
        idle = self.num_cmp("==", Val(s0, "int"), Val("0", "int")).v
        clean = self.num_cmp("==", Val(s0, "int"), Val(str(GENCLEAN), "int")).v
        self.guard(self.scalar("or", [Val(idle, "bool"), Val(clean, "bool")]), "RuntimeError: " + AWAITED)
    returned = r != "None"
    head = self.label()
    done = self.label()
    susp = self.label()
    thrown = self.label() if self.eh and self.gproto else ""
    self.br(head)
    self.place(head)
    self.gen_next(h, done, returned)
    self.br(susp)
    self.place(susp)
    self.gen_suspend("0", 1 if self.eh else 0, h if self.eh else Val("", ""), thrown)
    self.br(head)
    if thrown != "":
        self.place(thrown)
        ea = self.maddr("int", self.gen_promise(Val("", "")), str(GENEXC))
        e = Val(self.mload("exc", ea), "exc")
        self.mstore("int", "0", ea)
        lx = self.label()
        lt = self.label()
        self.cbr(self.exc_match(e, self.builtin_catch("GeneratorExit")), lx, lt)
        self.place(lx)
        self.gen_close(h)
        self.throw(e)
        self.place(lt)
        self.gen_throw_into(h, e, done, returned)
        self.br(susp)
    self.place(done)
    res = Val("null", "None") if not returned else self.coro_returned(h, r)
    if callee is not None:
        self.gen_drop(h)  # (it has returned: destroyed, LLVM may put its frame in this one's)
    return res


def gen_coro_returned(self, h: Val, r: str) -> Val:
    # what finished coroutine (or __await__'s generator) h returned, of type r: an int, in a
    # program where a module opts in to promoting ints, is read with its pointer (GENRETP: null
    # where it fits, as a coroutine of a module that does not opt in leaves it), and narrowed
    # where this module does not promote its ints, as a generator's value is (gen_value)
    if r != "int" or not int_program():
        return self.gen_returned(h, r)
    v = self.gen_returned(h, BIG)
    return v if self.read_policy() else self.big_narrow(v)


def gen_coro_method(self, o: Val, m: str, args: list[Node]) -> Val:
    # o.m(args) of coroutine o: send(None), throw(e) and close(), with which code runs a
    # coroutine. A coroutine that has finished cannot be resumed: send() and throw() raise
    # RuntimeError, where a generator's raise StopIteration
    if m == "close":
        if len(args) != 0:
            self.err(f"coroutine.close() takes no arguments ({len(args)} given)")
        if self.mcall is None or self.mcall is not self.stmtexpr:
            self.err("the value of coroutine.close() is not supported (it is what a coroutine returns as it closes): call close() as a statement")
        self.gen_close(o)
        return Val("null", "None")
    if m == "send" or m == "throw":
        if len(args) != 1 or args[0].kind == "kw" or args[0].kind == "starred":
            self.err(f"coroutine.{m}() takes exactly one argument" + (", the exception (throw(type, value, traceback) is deprecated and not supported)" if m == "throw" else ""))
        if m == "send":
            s = self.expr(args[0], "None")
            if s.t != "None":
                self.err(f"cannot send {typestr(s.t)} to a coroutine: send(None) is supported, as await sends it (a value would go to the yield of an awaitable's __await__, which Pystachy's coroutines do not pass on)")
        e = self.exc_operand(args[0]) if m == "throw" else Val("", "")
        p = self.gen_promise(o)
        s0 = self.mload("int", self.maddr("int", p, str(GENSTATE)))
        self.guard(self.num_cmp("==", Val(s0, "int"), Val(str(GENDONE), "int")).v, "RuntimeError: " + REUSED)
        done = self.label()
        r = cret(o.t)
        returned = r != "None"
        if m == "throw":
            self.gen_throw_into(o, e, done, returned)
        else:
            self.gen_next(o, done, returned)
        end = self.label()
        self.br(end)
        self.place(done)
        self.coro_stop(o, r)
        self.place(end)
        return Val("null", "None")
    if m == "__await__":
        self.err("coroutine.__await__() is not supported: await the coroutine")
    self.err(f"'coroutine' object attribute '{m}' is not supported" if m.startswith("cr_") or m.startswith("__") else f"'coroutine' object has no attribute '{m}'")
    return o


def gen_coro_stop(self, o: Val, r: str) -> None:
    # coroutine o has just finished, returning r, in a send() or throw(): StopIteration, whose
    # value is what it returned (in the try statement that reads it: stop_value), shown by str()
    # and repr() where it is a number, a bool or a str, which CPython shows so (other values'
    # str() may run code of the program's, which CPython runs only where the program asks for it)
    v = Val("null", "None") if r == "None" else self.coro_returned(o, r)
    self.stop_keep(v)
    if v.t in ["int", "float", "bool", "str", BIG]:
        self.throw(self.exc_value("StopIteration", [v]))
    else:
        self.raise_("StopIteration", self.sconst(""))


def is_send(e: Node, names: list[str]) -> bool:
    # is expression e N.send(None) of a variable N, or N.throw(X) of a builtin exception class X
    # or a call of one with literal arguments, which runs no code of the program's (N is added
    # to names)
    if e.kind != "call" or len(e.kids) != 2 or e.kids[0].kind != "attr" or e.kids[0].kids[0].kind != "name":
        return False
    a = e.kids[1]
    if e.kids[0].s == "send" and a.kind != "None":
        return False
    if e.kids[0].s == "throw":
        k = a.kids[0] if a.kind == "call" else a
        if k.kind != "name" or k.s not in EXCEPTIONS or (a.kind == "call" and len([x for x in a.kids[1:] if not is_const(x)]) > 0):
            return False
        names.append("=" + k.s)  # (stop_pattern checks that the program binds no such name)
    elif e.kids[0].s != "send":
        return False
    names.append(e.kids[0].kids[0].s)
    return True


def sends_only(body: list[Node], names: list[str], targets: list[str], counters: list[str], shown: list[str]) -> bool:
    # are statements body N.send(None)s, as statements or assigned to a name (in targets), pass,
    # x += k or x -= k of an int literal k (x in counters), print() of literals and names (in
    # shown), stop_pattern checking that those are numbers, bools or strs, and while True: loops
    # of those (stop_pattern): no other code, which might raise StopIteration (print() writes to
    # the program's stdout, which no object of the program's replaces)
    for st in body:
        if st.kind == "pass":
            continue
        if st.kind == "augassign" and (st.s == "+" or st.s == "-") and st.kids[0].kind == "name" and st.kids[1].kind == "int":
            counters.append(st.kids[0].s)
            continue
        if st.kind == "expr" and st.kids[0].kind == "call" and st.kids[0].kids[0].kind == "name" and st.kids[0].kids[0].s == "print" and len([a for a in st.kids[0].kids[1:] if not is_const(a) and a.kind != "name"]) == 0:
            shown.append("print")
            for a in st.kids[0].kids[1:]:
                if a.kind == "name":
                    shown.append(a.s)
            continue
        if st.kind == "expr" and is_send(st.kids[0], names):
            continue
        if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and is_send(st.kids[1], names):
            targets.append(st.kids[0].s)
            continue
        if st.kind == "while" and len(st.kids) == 2 and st.kids[0].kind == "True" and sends_only(st.kids[1].kids, names, targets, counters, shown):
            continue
        return False
    return True


def reads_value(n: Node, e: str) -> bool:
    # does code n read e.value in its own code (not that of the functions, classes, lambdas and
    # comprehensions it holds, which read e as a variable of theirs)
    if n.kind == "attr" and n.s == "value" and n.kids[0].kind == "name" and n.kids[0].s == e:
        return True
    if n.kind in ["def", "class", "subclass", "lambda", "listcomp", "setcomp", "dictcomp", "nestedcomp", "asynccomp"]:
        return False
    for k in n.kids:
        if reads_value(k, e):
            return True
    return False


def gen_stop_pattern(self, n: Node, hs: list[Node], vals: list[bool]) -> str:
    # the coroutine variable N where try statement n reads StopIteration.value: its one except
    # clause names the builtin StopIteration and binds e, which the clause's own code reads as
    # e.value and does not bind again; its body is N.send(None)s (or N.throw(X)s of a builtin
    # exception X, is_send), as statements or assigned to
    # names other than N and e, x += k of an int or float x and an int literal k, print() of
    # literals and of numbers, bools and strs, pass and while True: loops of those. Nothing else in the body
    # can raise StopIteration (a coroutine's own StopIteration leaves it as RuntimeError: PEP
    # 479), so where N holds a coroutine, the exception the clause catches is the one its
    # send(None) raises as it finishes, whose value that send keeps (stop_keep). "" otherwise:
    # e.value is rejected, as for any exception
    if len(hs) != 1 or vals[0] or hs[0].s == "" or hs[0].kids[0].kind != "name" or hs[0].kids[0].s != "StopIteration" or "StopIteration" in self.classes:
        return ""
    e = hs[0].s
    found: list[str] = []
    targets: list[str] = []
    counters: list[str] = []
    shown: list[str] = []
    if not sends_only(n.kids[0].kids, found, targets, counters, shown):
        return ""
    names = [x for x in found if not x.startswith("=")]
    if len(names) == 0:
        return ""
    for x in found:
        if x.startswith("="):
            if x[1:] in self.classes or x[1:] in self.ltype or x[1:] in self.gtypes or x[1:] in self.funcs:
                return ""  # (a name the program binds: its throw() argument may run its code)
        elif x != names[0]:
            return ""
    for x in counters:
        # (an int or float variable now, which x += 1 keeps one, and whose addition raises nothing)
        if stop_scalar(self, x) not in ["int", "float", BIG] or x in targets or x == names[0] or x == e:
            return ""
    for x in shown:
        # (print itself, the builtin; numbers, bools and strs, whose str() runs no code of the program's)
        if x == "print":
            if "print" in self.funcs or "print" in self.ltype or "print" in self.gtypes:
                return ""
        elif stop_scalar(self, x) not in ["int", "float", "bool", "str", BIG] or x in targets or x == names[0] or x == e:
            return ""
    if names[0] in targets or e in targets or names[0] == e or not reads_value(hs[0].kids[1], e) or binds(hs[0].kids[1], e, False) > 0:
        return ""
    return names[0]


def stop_scalar(self, x: str) -> str:
    # the type of variable x where a try statement starts (stop_pattern): a local's, or in module
    # code a global's; "" where it has none yet
    if self.modlevel:
        return self.gtypes[x] if x in self.gtypes else ""
    return self.ltype[x] if x in self.ltype else ""


def gen_stop_keep(self, v: Val) -> None:
    # coroutine o finished in N.send(None), returning v, in the body of a try statement that reads
    # the value of its StopIteration (stop_pattern): v is kept in the statement's slot, which its
    # except clause reads as e.value (stop_read)
    b = self.fn.build
    c = self.mcall
    if b.stopname == "" or c is None or c.kids[0].kind != "attr" or (c.kids[0].s != "send" and c.kids[0].s != "throw") or c.kids[0].kids[0].kind != "name" or c.kids[0].kids[0].s != b.stopname:
        return
    if b.stoptype == "":
        b.stoptype = v.t
        b.stopslot = "none" if v.t == "None" else self.alloca(v.t, "")
    elif b.stoptype != v.t:
        b.stoptype = "?"  # (sends of coroutines that return different types: not read)
        return
    if v.t != "None":
        self.mstore(v.t, v.v, b.stopslot)


def gen_stop_read(self, n: Node) -> Val:
    # e.value (attribute node n) in the except clause of a try statement that reads it
    # (stop_pattern): what the coroutine returned, which its send(None) kept (stop_keep); Val("", "")
    # where n is no such read
    b = self.fn.build
    if n.s != "value" or b.stopvar == "" or n.kids[0].kind != "name" or n.kids[0].s != b.stopvar or b.stopslot == "" or b.stoptype == "?":
        return Val("", "")
    if b.stoptype == "None":
        return Val("null", "None")
    return Val(self.mload(b.stoptype, b.stopslot), b.stoptype)
