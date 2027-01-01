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
from src.pystachy_compiler.diagnostics import int_program, shown
from src.pystachy_compiler.frames import Exit
from src.pystachy_compiler.generators import AGEN_CLOSE, AGEN_SENT, binds, stop_kept, stop_raise, stop_value, yield_snapshot
from src.pystachy_compiler.ir import Loop, Try, Val
from src.pystachy_compiler.symbols import FnInfo
from src.pystachy_compiler.names import short
from src.pystachy_compiler.specs import BIG, BIGOPT, EXCEPTIONS, GENCLEAN, GENDONE, GENEXC, GENRET, GENSTATE, GENVAL
from src.pystachy_compiler.syntax import Node, has_kind, mk
from src.pystachy_compiler.utils import coro_is, cret, fbits, is_const, lib_source, meet, gelem, gsend, is_coro, is_dict, is_gen, is_list, is_opt, is_set, is_tuple, is_vtuple, return_identity, tname, typestr, unopt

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
        if st.kind == kind and suspends(st.kids[-1]):
            return True
        for k in st.kids:
            if (k.kind == "block" and awaits_in(k.kids, kind)) or (k.kind == "except" and awaits_in(k.kids[1].kids, kind)):
                return True
    return False


def has_async_stmt(n: Node) -> bool:
    # does code n hold an async with or async for statement (in the functions it defines too)
    if async_stmt(n):
        return True
    for k in n.kids:
        if has_async_stmt(k):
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
        # (async with and async for suspend in regions of their own, as a try statement's)
        f.gtry = f.gtry or has_kind(st, "try") or has_async_stmt(st)
    f.gclose = suspends(d.kids[2]) or f.gwith or f.gtry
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


def agen_problem(n: Node, guarded: bool, stmt: bool) -> str:
    # what Pystachy does not compile in code n of an async generator function's body, else "":
    # a yield whose value is read (what asend() sends it), yield from and a return with a value
    # (CPython's SyntaxErrors), and a yield in a try statement or a with or async with block
    # (guarded), where dropping the generator would run its code (AGEN_CLOSE). stmt: n is the
    # expression of an expression statement
    k = n.kind
    if k == "def" or k == "class" or k == "subclass" or k == "lambda":
        return ""
    if k == "yield" and n.s == "from":
        return "'yield from' inside async function"
    if k == "yield" and not stmt:
        return AGEN_SENT
    if k == "yield" and guarded:
        return AGEN_CLOSE
    if k == "return" and len(n.kids) > 0 and n.kids[0].kind != "None":
        return "'return' with value in async generator"
    inner = guarded or k == "try" or k == "with"
    for j in range(len(n.kids)):
        why = agen_problem(n.kids[j], inner, k == "expr" and j == 0)
        if why != "":
            return why
    return ""


def gen_agen_type(self, y: str) -> str:
    # the type of the objects that a call of an async generator function makes, which yield y:
    # coro[Y,None,None]. No value of that type leaves the async for that iterates it (agen_call),
    # where FnInfo.agen, not the type, tells it from a coroutine's
    return self.ctype("coro", [y, "None", "None"])


def gen_agen_declare(self, f: FnInfo, d: Node) -> str:
    # async def f (def d) whose own body yields: an async generator function (PEP 525). It
    # compiles as a coroutine does, and its yields give the items (GENRET 1:
    # generators.gen_yield_stmt) to the async for, or the asynchronous comprehension, that
    # iterates the object a call makes, the one place a call may make one (gen_async_for,
    # agen_call). Its type: coro[Y,None,None] (ret), Y its annotation's (AsyncGenerator[Y],
    # AsyncGenerator[Y, None], AsyncIterator[Y] or AsyncIterable[Y]) or else, as a template's,
    # its first yield's for each call's argument types. The error where Pystachy does not
    # compile it, else ""
    body = d.kids[2].kids
    for st in body:
        why = agen_problem(st, False, False)
        if why != "":
            return f"{short(d.s)}() is not supported: {why}"
    f.gen = True
    f.aio = True
    f.agen = True
    f.gwith = awaits_in(body, "with")
    f.gtry = False
    for st in body:
        f.gtry = f.gtry or has_kind(st, "try") or has_async_stmt(st)
    f.gclose = suspends(d.kids[2]) or f.gwith or f.gtry
    f.gsend = "None"
    f.gret = "None"
    f.gretinfer = False
    if d.kids[1].kind == "noann":
        f.generic = True  # (its first yield decides what it yields, for each call's argument types)
        f.ret = ""
        return ""
    n = d.kids[1]
    if n.kind == "str":
        n = self.parse_expr(n.s)
    base = self.typing_ref(n.kids[0]) if n.kind == "index" else ""
    shape = "an async generator function's return annotation must be AsyncGenerator[Y, None], AsyncIterator[Y] or AsyncIterable[Y]"
    if base != "AsyncGenerator" and base != "AsyncIterator" and base != "AsyncIterable":
        return f"{short(d.s)}() is not supported: {shape}"
    a = n.kids[1].kids if n.kids[1].kind == "tuple" else [n.kids[1]]
    if len(a) == 2 and base == "AsyncGenerator" and a[1].kind != "None":
        return f"{short(d.s)}() is not supported: what asend() sends an async generator is not supported: annotate it AsyncGenerator[Y, None]"
    if len(a) != 1 and not (len(a) == 2 and base == "AsyncGenerator"):
        return f"{short(d.s)}() is not supported: {shape}"
    why = self.ann_problem(a[0], False) if a[0].kind != "None" else ""
    if why != "":
        return f"{short(d.s)}() is not supported: return annotation: {why}"
    f.ret = self.agen_type("None" if a[0].kind == "None" else self.typeof(a[0]))
    return ""


def gen_coro_settle(self, f: FnInfo) -> None:
    # async def f, being compiled, once a return has decided what it returns (gret): the type
    # of its coroutines, which its calls compiled from now on make. An async generator's comes of
    # its yields (agen_type): None where none is reached
    if f.agen:
        if f.ret == "":
            f.ret = self.agen_type("None")
    elif f.gret != "":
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
        return self.await_object(v, want, n.s)
    if t == "dyn":
        self.err("await of an Any value is not supported: annotate what it holds (a coroutine, or an object whose __await__ is a generator method)")
    if not plain_awaited(t):
        self.err(f"await of a value of {typestr(t)} is not supported: await a coroutine, or an object whose __await__ is a generator method")
    self.raise_("TypeError", self.sconst(not_awaitable(n.s, t)))
    return self.await_dead(want)


def plain_awaited(t: str) -> bool:
    # is t a type of builtin values, none awaitable, whose objects' type name tname gives (for
    # CPython's TypeError as await finds one): no union, Any or exception, whose name is the
    # value's own
    return t in ["int", "float", "bool", "str", "bytes", "None", BIG] or "?" not in t and (is_list(t) or is_dict(t) or is_set(t) or is_tuple(t) or is_vtuple(t) or is_gen(t))


def gen_await_object(self, v: Val, want: str, kind: str = "") -> Val:
    # await of v, an object of a class of the program: its __await__(), a generator method, is
    # run as await runs a coroutine; its value is what that generator returns
    t = v.t
    for k in self.classes:
        if k != t and self.derives(k, t) and "__await__" in self.classes[k].methods and self.classes[k].methods["__await__"].cls == k:
            self.err(f"await of a {short(t)} object is not supported where a class derived from it, {short(k)}, defines its own __await__: await an object whose class is known")
    if "__await__" not in self.classes[t].methods:
        self.raise_("TypeError", self.sconst(not_awaitable(kind, t)))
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
    if it.t in ["int", BIG, "float", "bool", "str", "bytes", "None"] or it.t in self.classes and not self.is_iterator(it.t):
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


def gen_coro_returned(self, h: Val, r: str, keep: bool = False) -> Val:
    # what finished coroutine (or __await__'s generator) h returned, of type r: an int, in a
    # program where a module opts in to promoting ints, is read with its pointer (GENRETP: null
    # where it fits, as a coroutine of a module that does not opt in leaves it), and narrowed
    # where this module does not promote its ints, as a generator's value is (gen_value)
    if (r != "int" and r != "opt[int]") or not int_program():
        return self.gen_returned(h, r, keep)
    if r == "opt[int]":
        # (an int | None, which a coroutine's type names as a 64-bit one: the box that gen.ret
        # keeps, a promoting int's past 64 bits (gen_ret), read as the 64-bit one's word, with its
        # identity, and taken as the promoting one it is, which a 64-bit one's box is too)
        v = self.gen_returned(h, r, keep)
        w = Val(v.v, BIGOPT).identity(v)
        return w if self.read_policy() else self.big_opt_narrow(w)
    v = self.gen_returned(h, BIG, keep)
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
    elif stop_kept(self) and v.t != "None":
        # (its args too, where the program reads them: generators.stop_kept)
        stop_value(self, v)
        stop_raise(self, "")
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
    # the coroutine variable N where try statement n reads StopIteration.value: one of its except
    # clauses names the builtin StopIteration, alone, and binds e, which the clause's own code
    # reads as e.value and does not bind again; its body is N.send(None)s (or N.throw(X)s of a builtin
    # exception X, is_send), as statements or assigned to
    # names other than N and e, x += k of an int or float x and an int literal k, print() of
    # literals and of numbers, bools and strs, pass and while True: loops of those. Nothing else in the body
    # can raise StopIteration (a coroutine's own StopIteration leaves it as RuntimeError: PEP
    # 479), so where N holds a coroutine, the exception the clause catches is the one its
    # send(None) raises as it finishes, whose value that send keeps (stop_keep). "" otherwise:
    # e.value is rejected, as for any exception
    stops = [j for j in range(len(hs)) if not vals[j] and hs[j].kids[0].kind == "name" and hs[j].kids[0].s == "StopIteration"]
    if len(stops) != 1 or hs[stops[0]].s == "" or "StopIteration" in self.classes:
        return ""
    h = hs[stops[0]]
    e = h.s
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
    if names[0] in targets or e in targets or names[0] == e or not reads_value(h.kids[1], e) or binds(h.kids[1], e, False) > 0:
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
        b.stopid = self.alloca("dyn", "") if return_identity(v.t, self.idhere()) else ""
    elif b.stoptype != v.t:
        b.stoptype = "?"  # (sends of coroutines that return different types: not read)
        return
    if v.t != "None":
        self.mstore(v.t, v.v, b.stopslot)
    if b.stopid != "":
        self.mem_store(Val(b.stopid, "&dyn"), self.dyn_id_arg(v))  # (its identity box: gen_returned)


def gen_stop_read(self, n: Node) -> Val:
    # e.value (attribute node n) in the except clause of a try statement that reads it
    # (stop_pattern): what the coroutine returned, which its send(None) kept (stop_keep); Val("", "")
    # where n is no such read
    b = self.fn.build
    if n.s != "value" or b.stopvar == "" or n.kids[0].kind != "name" or n.kids[0].s != b.stopvar or b.stopslot == "" or b.stoptype == "?":
        return Val("", "")
    if b.stoptype == "None":
        return Val("null", "None")
    v = Val(self.mload(b.stoptype, b.stopslot), b.stoptype)
    return yield_snapshot(self, v, self.mem_load(Val(b.stopid, "&dyn")).v) if b.stopid != "" else v


def not_awaitable(kind: str, t: str) -> str:
    # CPython 3.13's TypeError where await of kind finds a t: an await node's s, "" for await
    # itself, or an implicit await of async with or async for
    if kind == "aenter" or kind == "aexit":
        return f"'async with' received an object from __{kind}__ that does not implement __await__: {tname(t)}"
    if kind == "anext":
        return f"'async for' received an invalid object from __anext__: {tname(t)}"
    return f"object {tname(t)} can't be used in 'await' expression"


def async_stmt(n: Node) -> bool:
    # is n an async with or async for statement: Parser.module leaves each as its with or for
    # node, marked async (s)
    return (n.kind == "with" or n.kind == "for") and n.s == "async"


def suspends(n: Node) -> bool:
    # may code n suspend the coroutine it is in: an await, or an async with or async for (whose
    # awaits are implicit), outside the functions, classes and lambdas it defines
    if n.kind == "await" or async_stmt(n):
        return True
    if n.kind == "def" or n.kind == "class" or n.kind == "subclass" or n.kind == "lambda":
        return False
    for k in n.kids:
        if suspends(k):
            return True
    return False


def gen_async_with(self, n: Node) -> None:
    # async with A as a, B as b: body (with node n, PEP 492): async with A as a: async with B as b:
    # body, each manager an object of a class of the program (async_cm)
    line = n.line
    it = n.kids[0]
    rest = n.kids[1:-1]
    body = [mk("with", "async", line, rest + [n.kids[-1]])] if len(rest) > 0 else n.kids[-1].kids
    m = self.expr(it.kids[0], "")
    c = unopt(m.t)
    if c not in self.classes:
        self.err(f"'{tname(m.t)}' object does not support the asynchronous context manager protocol ('async with' takes objects of classes that define __aenter__ and __aexit__)")
    ms = self.classes[c].methods
    if "__aenter__" not in ms:
        self.err(f"'{tname(c)}' object does not support the asynchronous context manager protocol")
    if "__aexit__" not in ms:
        self.err(f"'{tname(c)}' object does not support the asynchronous context manager protocol (missed __aexit__ method)")
    m = self.unwrap(m, "TypeError: 'NoneType' object does not support the asynchronous context manager protocol") if is_opt(m.t) else m
    self.notnone(m, "TypeError: 'NoneType' object does not support the asynchronous context manager protocol")
    # as with_cm compiles a with statement: __aenter__()'s value is awaited, then body runs as the
    # body of a try statement whose except clause awaits __aexit__(type(e), e, tb), which
    # suppresses e if what it returns is true (else e goes on); its else block, and a break,
    # continue or return out of body, await __aexit__(None, None, None). The manager is a value
    # node, no variable: no name of the program's can hold it
    mv = self.vnode(m)
    v = self.expr(mk("await", "aenter", line, [mk("call", "", line, [mk("attr", "__aenter__", line, [mv])])]), "")
    f = ms["__aexit__"]
    tb = mk("None", "", line, [])
    tt = f.ptypes[3] if len(f.ptypes) > 3 else ""
    if tt in self.classes and shown(tt) == "_pystachy_types.TracebackType":
        tb = self.vnode(self.new_obj(tt))
    exc = mk("await", "aexit", line, [mk("call", "", line, [mk("attr", "__aexit__", line, [mv]), mk("excinfo", "type", line, []), mk("excinfo", "value", line, []), tb])])
    ok = mk("expr", "", line, [mk("await", "aexit", line, [mk("call", "", line, [mk("attr", "__aexit__", line, [mv]), mk("None", "", line, []), mk("None", "", line, []), mk("None", "", line, [])])])])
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


def gen_async_for(self, n: Node, hide: list[str] | None = None) -> None:
    # async for T in E: body [else: rest] (for node n, PEP 492): it = E.__aiter__(), then for each
    # item T = await it.__anext__() and body, until the await raises StopAsyncIteration, which
    # ends the loop as exhaustion does (rest runs); break leaves past rest, continue takes the
    # next item. Only the await is in the region whose landing block takes StopAsyncIteration:
    # what T's assignment and body raise goes on. E is an object of a class of the program
    line = n.line
    held = self.fn.build.agenfor
    self.fn.build.agenfor = n.kids[1]  # (the one call that may make an async generator: agen_call)
    o = self.expr(n.kids[1], "")
    self.fn.build.agenfor = held
    if self.gencallf is not None and self.gencallf.agen and self.gencall != "" and o.v == self.gencall:
        self.gencall = ""
        self.agen_for(n, o, hide)
        return
    c = unopt(o.t)
    if c not in self.classes or "__aiter__" not in self.classes[c].methods:
        self.err(f"'async for' requires an object with __aiter__ method, got {tname(o.t)}" + ("" if c in self.classes else " ('async for' takes objects of classes that define __aiter__, whose object defines __anext__)"))
    nomsg = "TypeError: 'async for' requires an object with __aiter__ method, got NoneType"
    o = self.unwrap(o, nomsg) if is_opt(o.t) else o
    self.notnone(o, nomsg)
    it = self.expr(mk("call", "", line, [mk("attr", "__aiter__", line, [self.vnode(o)])]), "")
    u = unopt(it.t)
    if u not in self.classes or "__anext__" not in self.classes[u].methods:
        self.err(f"'async for' received an object from __aiter__ that does not implement __anext__: {tname(it.t)}")
    nxmsg = "TypeError: 'async for' received an object from __aiter__ that does not implement __anext__: NoneType"
    it = self.unwrap(it, nxmsg) if is_opt(it.t) else it
    self.notnone(it, nxmsg)
    if hide is not None:
        self.hide(hide)  # (an asynchronous comprehension's variables, once its iterable is evaluated, as for_'s)
    body = n.kids[2].kids
    l1 = self.label()  # (the next item)
    l2 = self.label()  # (the body)
    l3 = self.label()  # (exhausted: the else block, or past the loop)
    lp = Loop("while", l1, l2, l1, l3)
    self.fn.loops.append(lp)
    after = self.forget(body, n.kids[0])
    # the try's mark and the exception being handled, which StopAsyncIteration's landing block
    # restores (relative to where the coroutine resumed last, as a try statement's: landing)
    mark = Val(self.rt("pys_try_mark", "i64", []), "int")
    if self.fn.gbase != "":
        mark = Val(self.scalar("sub", [mark, Val(self.mload("int", self.fn.gbase), "int")]), "int")
    old = self.exc_mark()
    slot = self.alloca("exc", "")
    landing = self.label()
    tr = Try(self.label())
    tr.landing = landing
    tr.exit = l3
    self.fn.tries.append(tr)
    self.br(l1)
    self.place(l1)
    outer = self.handler
    self.handler = landing
    self.place(tr.body)
    v = self.expr(mk("await", "anext", line, [mk("call", "", line, [mk("attr", "__anext__", line, [self.vnode(it)])])]), "")
    self.handler = outer
    self.br(l2)
    self.place(l2)
    self.assign(n.kids[0], v)
    brks = self.loop(body, lp)
    self.br(lp.step)
    self.narrowed = dict(after)
    e = self.landing(landing, slot, mark)
    yes = self.label()
    no = self.label()
    self.cbr(self.exc_match(e, self.builtin_catch("StopAsyncIteration")), yes, no)
    self.place(no)
    self.throw(e)
    self.place(yes)
    self.exc_back(old)
    self.br(l3)
    ends = [after]
    if body is not self.elsekids:
        ends.extend(brks)
    self.narrowed = meet(ends)
    self.place(l3)


def gen_agen_call(self, n: Node, v: Val) -> Val:
    # v, the value of call n: where a call of an async generator function made it, an error but
    # for the call an async for iterates (FnBuild.agenfor), the loop that owns the object
    f = self.gencallf
    if f is not None and f.agen and self.gencall != "" and v.v == self.gencall and self.fn.build.agenfor is not n:
        self.err(f"an async generator object is supported where async for iterates it as the call makes it, as in async for x in {short(f.name)}(...) or [x async for x in {short(f.name)}(...)]: storing, passing, returning or awaiting it, iterating it twice, its __aiter__(), __anext__(), asend(), athrow() and aclose(), and aiter() and anext() of it are not supported")
    return v


def gen_agen_callee(self, c: Node) -> bool:
    # is c a call of an async generator function or method, of positional and keyword arguments
    # (which runs none of its code), as the code here resolves it
    if c.kind != "call" or len([a for a in c.kids[1:] if a.kind == "starred" or a.kind == "dstar"]) > 0:
        return False
    f = c.kids[0]
    if f.kind == "name" and f.s not in self.ltype and f.s in self.funcs:
        return self.funcs[f.s].agen
    if f.kind == "attr" and f.kids[0].kind == "name":
        t = unopt(self.dry(f.kids[0]))
        return t in self.classes and f.s in self.classes[t].methods and self.classes[t].methods[f.s].agen
    return False


def gen_agen_genexp(self, n: Node) -> Val:
    # an asynchronous generator expression n (generators.async_genexp): where an async for, or
    # an asynchronous comprehension, iterates it (FnBuild.agenfor), the object of its function,
    # an async generator's (genexp_value), which that loop owns; anywhere else an error
    if self.fn.build.agenfor is not n:
        self.err("an asynchronous generator expression is supported where async for, or an asynchronous comprehension, iterates it, as in async for y in (x async for x in it) or [y async for y in (await f(x) for x in xs)]; elsewhere make a list of the items with an asynchronous list comprehension, [... async for ...]")
    return self.genexp_value(n, True)


def gen_agen_for(self, n: Node, h: Val, hide: list[str] | None) -> None:
    # async for T in f(...) [else: rest] of an async generator function f (PEP 525), whose call
    # made h, which this loop owns, stepping it. Where h finishes, the loop ends as exhaustion
    # does (rest runs); where it suspends at a yield (GENRET 1), T takes the item (GENVAL, with a
    # number's identity companion) and the body runs; where it suspends at an await (GENRET 0),
    # the coroutine being compiled suspends too and steps h again once resumed, throwing into h
    # what is thrown into it (throw(), a task's cancellation), which may make h yield, finish or
    # raise, or closing h (close()), as gen_await_handle does. h is dropped (gen.drop) where the
    # loop is left: at its end, at break and at return, and where an exception leaves it, as
    # owned_loop drops a for loop's generators. Left so, h is suspended at a yield, where nothing
    # of it runs as it closes (agen_problem, generators.AGEN_CLOSE): its frame goes, with what
    # only it held. (Its frame may be in this function's: CoroElide)
    line = n.line
    y = gelem(h.t)
    if hide is not None:
        self.hide(hide)  # (an asynchronous comprehension's variables, once its iterable is evaluated, as for_'s)
    body = n.kids[2].kids
    drops = [mk("gendrop", "", line, [self.vnode(h)])]
    outer = self.handler
    mark = Val(self.rt("pys_try_mark", "i64", []), "int")
    if self.fn.gbase != "":
        mark = Val(self.scalar("sub", [mark, Val(self.mload("int", self.fn.gbase), "int")]), "int")
    slot = self.alloca("exc", "")
    hf = self.label()
    fx = Exit("finally", "agen", outer)  # (generators.agen_close_runs)
    fx.body = drops
    fx.nloops = len(self.loops)
    fx.nexcs = len(self.excs)
    self.exits.append(fx)
    tr = Try(self.label())
    tr.final = hf
    self.fn.tries.append(tr)
    self.handler = hf
    ek = self.elsekids
    eb = self.elsebrk
    brk = ""
    if body is self.elsekids:
        # (async for ... else: break skips the else block, which runs after the loop's end: it drops h first)
        brk = self.label()
        self.elsebrk = brk
    l1 = self.label()  # (the next step)
    l2 = self.label()  # (the body)
    l3 = self.label()  # (h finished, or a break: h is dropped)
    chk = self.label()
    item = self.label()
    susp = self.label()
    thrown = self.label() if self.eh and self.gproto else ""
    lp = Loop("while", l1, l2, l1, l3)
    self.fn.loops.append(lp)
    after = self.forget(body, n.kids[0])
    self.br(tr.body)
    self.place(tr.body)
    self.br(l1)
    self.place(l1)
    self.gen_next(h, l3)
    self.br(chk)
    self.place(chk)
    flag = self.mload("int", self.maddr("int", self.gen_promise(h), str(GENRET)))
    self.cbr(self.num_cmp("!=", Val(flag, "int"), Val("0", "int")).v, item, susp)
    self.place(susp)
    self.gen_suspend("0", 1 if self.eh else 0, h if self.eh else Val("", ""), thrown)
    self.br(l1)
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
        self.gen_throw_into(h, e, l3, False)
        self.br(chk)
    self.place(item)
    p = self.gen_promise(h)
    self.mstore("int", "0", self.maddr("int", p, str(GENRET)))
    v = self.gen_value(p, y)
    self.br(l2)
    self.place(l2)
    self.assign(n.kids[0], v)
    brks = self.loop(body, lp)
    self.br(lp.step)
    self.narrowed = dict(after)
    self.elsekids = ek
    self.elsebrk = eb
    self.exits.pop()
    self.handler = outer
    tr.exit = self.label()
    self.place(l3)
    self.stmts(drops)
    self.br(tr.exit)
    if brk != "":
        self.place(brk)
        self.stmts(drops)
        self.br(eb)
    e = self.landing(hf, slot, mark)
    self.stmts(drops)
    self.throw(e)
    ends = [after]
    if body is not self.elsekids:
        ends.extend(brks)
    self.narrowed = meet(ends)
    self.place(tr.exit)


def gen_coro_prim(self, name: str, args: list[Node]) -> Val:
    # lib/_pystachy_coro.py's step primitives, in that module only, which asyncio's Task uses to
    # run its coroutine (a step that tells it has finished, and its value, without raising
    # StopIteration, whose value has no static type): __pys_coro_step(c) sends None to coroutine
    # c, __pys_coro_throw(c, e) throws exception e into it; each gives True where c finished then,
    # its value kept in its promise (GENRET, marked kept by GENVAL 1: the value word nothing reads
    # once it has finished), False where it suspended, and lets what c raises go on, as send()
    # and throw() do. __pys_coro_result(c) gives what finished c returned, once: the kept value is
    # cleared as it is read, and a coroutine that has not finished, or whose value was read
    # already, raises RuntimeError. The kept value lives in c's frame, which the collector scans
    # while c is reachable
    nargs = 2 if name == "__pys_coro_throw" else 1
    if (name != "__pys_coro_step" and name != "__pys_coro_throw" and name != "__pys_coro_result" and name != "__pys_coro_is" and name != "__pys_coro_peek") or len(args) != nargs or self.curfn.mod != "_pystachy_coro" or not lib_source(self.curfn.node.line, self.libdir, "_pystachy_coro.py") or len([a for a in args if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar"]) > 0:
        self.err(f"name '{name}' is not defined")
    if name == "__pys_coro_is":
        # whether the value is a coroutine, which its static type decides (gen_static, which
        # compiles only one branch of an if on it): asyncio's iscoroutine(), and its choice of
        # a coroutine, which it wraps in a Task, or a future, which it takes as it is
        r = coro_is(self.static_type(args[0], True))
        if r < 0:
            self.err(f"a coroutine or a future is expected, not {typestr(self.static_type(args[0], True))}: give the value a static type")
        self.expr(args[0], "")
        return Val("true" if r == 1 else "false", "bool")
    c = self.expr(args[0], "")
    if not is_coro(c.t):
        self.err(f"a coroutine was expected, got {typestr(c.t)}")
    p = self.gen_promise(c)
    st = self.maddr("int", p, str(GENSTATE))
    kept = self.maddr("int", p, str(GENVAL))
    s0 = self.mload("int", st)
    if name == "__pys_coro_result" or name == "__pys_coro_peek":
        # (peek reads the kept value and keeps it, as asyncio's Task does, which holds its
        # coroutine as CPython's holds its result)
        done = self.num_cmp("==", Val(s0, "int"), Val(str(GENDONE), "int")).v
        has = self.num_cmp("==", Val(self.mload("int", kept), "int"), Val("1", "int")).v
        ok = self.scalar("and", [Val(done, "bool"), Val(has, "bool")])
        self.guard(self.scalar("xor", [Val(ok, "bool"), Val("true", "bool")]), "RuntimeError: no result of the coroutine is kept: it has not finished, or its result was read already")
        if name == "__pys_coro_result":
            self.mstore("int", "0", kept)
        r = cret(c.t)
        if r == "None":
            return Val("null", "None")
        return self.coro_returned(c, r, name == "__pys_coro_peek")
    self.guard(self.num_cmp("==", Val(s0, "int"), Val(str(GENDONE), "int")).v, "RuntimeError: " + REUSED)
    e = self.exc_operand(args[1]) if name == "__pys_coro_throw" else Val("", "")
    res = self.alloca("bool", "")
    done = self.label()
    end = self.label()
    if name == "__pys_coro_throw":
        self.gen_throw_into(c, e, done, True)
    else:
        self.gen_next(c, done, True)
    self.mstore("bool", "false", res)
    self.br(end)
    self.place(done)
    self.mstore("int", "1", kept)
    self.mstore("bool", "true", res)
    self.br(end)
    self.place(end)
    return Val(self.mload("bool", res), "bool")
