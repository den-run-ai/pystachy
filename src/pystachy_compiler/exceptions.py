"""Exceptions component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.analysis import (
    binds_as,
    binds_other,
    clause_reader,
    collect,
    deleted,
    globals_in,
    has_finally,
    local_names,
    other_bindings,
    reads,
)
from src.pystachy_compiler.coroutines import suspends
from src.pystachy_compiler.diagnostics import EXCARGS, LISTSTUBS, STUBS, NeedArgs, Rejoin, dynamic_program, shown, stub_key, where
from src.pystachy_compiler.frames import Exit
from src.pystachy_compiler.ir import Data, Ins, Try, Val, tmpname
from src.pystachy_compiler.symbols import FnInfo
from src.pystachy_compiler.names import LOCALRAISE, MULTIRUN, own_name, owner, short
from src.pystachy_compiler.specs import (
    BIG,
    BIGOPT,
    EXCBASES,
    FROZENERR,
    EXCEPTIONS,
    EXCKW,
    HELD,
    EXCARGS_UNKNOWN,
    NONEVAR,
    PYBUILTINS,
    STALE,
    exc_base_of,
    exc_derives,
    is_excname,
)
from src.pystachy_compiler.syntax import NOKIDS, Node, has_kind, mk, put_kid, put_kids
from src.pystachy_compiler.unions import field_value
from src.pystachy_compiler.utils import (
    is_callable,
    is_dict,
    is_list,
    lib_file,
    is_const,
    is_opt,
    is_sopt,
    is_tuple,
    is_union,
    is_vtuple,
    meet,
    numeric_identity,
    pure_arg,
    targs,
    tname,
    typestr,
    umembers,
    unopt,
)


def gen_try_(self, n: Node) -> None:
    # try: B / except C1 as e: H1 / ... / else: L / finally: F. An exception raised in B goes to
    # the landing block of the except clauses (hE), one raised in a clause or L to that of F
    # (hF): from a call that may raise through the unwinder (an invoke), from a raise of this
    # function directly (see eh_ir). hE tests the clauses in order (exc.match) and throws again
    # what none catches; hF runs a copy of F and throws again. B and L, and each clause that
    # ends, go on to one copy of F; a break, continue or return out of the statement runs one
    # of its own (see leave), as CPython compiles F once for each way out. A clause whose name
    # may be read after it has a landing block of its own, which unbinds the name
    if n.s == "*":
        self.err("'except*' is not supported")
    hs: list[Node] = []
    orelse: list[Node] = []
    fin: list[Node] = []
    hasfin = False
    for k in n.kids[1:]:
        if k.kind == "except":
            put_kid(k, 0, self.clause_or(k.kids[0]))
            hs.append(k)
        elif k.s == "else":
            orelse = k.kids
        else:
            fin = k.kids
            hasfin = True
    # what narrowed holds (see narrow_by) where an exception may come from: in a clause, what
    # held before the statement but for the names B binds; in F on the way out of an
    # exception, but for those that B, L and the clauses bind; after the statement, what holds
    # at the end of each way that goes on (ends)
    hst = self.unnarrowed([n.kids[0].kids])
    fst = self.unnarrowed([n.kids[0].kids, orelse] + [h.kids[1].kids for h in hs])
    # a clause's expression may bind too, by := (except f(x := v):): clause j's runs after those
    # of the clauses before it (hsts[j]) and its body after its own (hsts[j + 1]); F on the way
    # out of an exception may follow any of them
    hsts: list[dict[str, str]] = []
    for j in range(len(hs) + 1):
        hsts.append(self.forget_walrus(hst, [h.kids[0] for h in hs[:j]], True))
    fst = self.forget_walrus(fst, [h.kids[0] for h in hs], True)
    # a clause whose classes values hold (catch_values, typed as where the clause runs, hsts)
    # tests them at run time, "\2" for its set
    vals: list[bool] = []
    sets: list[str] = []
    before = self.narrowed
    for h in hs:
        self.line = h.line
        self.narrowed = dict(hsts[len(vals)])
        vals.append(self.catch_values(h.kids[0]))
        self.narrowed = before
        sets.append("\x02" if vals[-1] else self.catches(h))
    self.line = n.line
    ends: list[dict[str, str]] = []
    # the try notes the depth of the unwind actions (pys_exc_begin runs those added since) and
    # the exception being handled, which every way out of its clauses restores
    mark = Val(self.rt("pys_try_mark", "i64", []), "int")
    if self.fn.gbase != "":
        mark = Val(self.scalar('sub', [mark, Val(self.mload('int', self.fn.gbase), 'int')]), "int")  # (see landing)
    old = self.exc_mark()
    slot = self.alloca("exc", "")
    outer = self.handler
    he = self.label() if len(hs) > 0 else ""
    hf = self.label() if hasfin else ""
    done = self.label()
    tr = Try(self.label())
    tr.landing = he
    tr.final = hf
    tr.exit = done
    self.fn.tries.append(tr)
    self.branch += 1
    fx = Exit("finally", "", outer)
    if hasfin:
        fx.body = fin
        fx.nloops = len(self.loops)
        fx.nexcs = len(self.excs)
        if has_finally(fin):
            # a finally block that holds one: compiled once, after the rest of the statement,
            # where each way out stores its index and jumps (leave), else the copies of copies
            # would grow exponentially with the nesting (CPython's bytecode does)
            fx.entry = self.label()
            fx.sel = self.alloca("int", "")
        self.exits.append(fx)
    self.handler = he if he != "" else hf
    self.place(tr.body)
    # (StopIteration.value of a coroutine's send(None) in the body, read in the except clause:
    # coroutines.stop_pattern)
    sb = self.fn.build
    stopped = [sb.stopname, sb.stopslot, sb.stoptype, sb.stopvar, sb.stopid]
    sb.stopname = self.stop_pattern(n, hs, vals)
    pattern = sb.stopname != ""
    if pattern:
        sb.stopslot = ""
        sb.stoptype = ""
        sb.stopid = ""
    self.stmts(n.kids[0].kids)
    sb.stopname = stopped[0]
    self.handler = hf if hasfin else outer
    if len(orelse) > 0 and not (self.term and self.curfn.inst):
        tr.orelse = self.label()
        self.place(tr.orelse)
        self.stmts(orelse)
    live = not self.term  # (does any path go on to done)
    if live:
        ends.append(self.narrowed)
    self.br(done)
    if he != "":
        e = self.landing(he, slot, mark)
        nxt = ""
        for j in range(len(hs)):
            h = hs[j]
            self.line = h.line
            if h.s != "" and not self.modlevel and h.s in self.gdecl:
                self.err(f"except ... as {h.s}, of the global '{h.s}', in a function is not supported: the end of the clause deletes the global, as del would")
            # (a clause of values: catch_test reads and validates each item before matching)
            for c in (h.kids[0].kids if h.kids[0].kind == "tuple" else [h.kids[0]] if h.kids[0].kind == "name" else NOKIDS) if not vals[j] else NOKIDS:
                self.modchk(c)  # (read through an import that may have raised)
                if (c.chk or self.foreign(c.s)) and c.s in self.gflag and c.s in self.classes:
                    # a class whose class statement may not have run yet
                    self.guard(self.scalar('xor', [Val(self.mload('bool', f'@g.{c.s}.def'), 'bool'), Val('true', 'bool')]), self.unbound(c.s))
            if vals[j]:
                # the clause's expression, evaluated when an exception gets to the clause (where
                # what held before the statement holds, but for what the clauses before it bound),
                # then its classes tested in turn
                self.narrowed = dict(hsts[j])
                l = self.label()
                nxt = self.label()
                self.cbr(self.catch_test(e, h.kids[0]).v, l, nxt)
                self.place(l)
            elif sets[j] != "":
                l = self.label()
                nxt = self.label()
                self.cbr(self.exc_match(e, sets[j]), l, nxt)
                self.place(l)
            self.narrowed = dict(hsts[j + 1])
            if h.s != "":
                self.bind_as(h.s, e, "exc" if vals[j] else self.as_type(h), h)
            x = Exit("handler", old, self.handler)
            x.name = h.s
            x.imported = h.mchk
            if x.imported != "":
                # Only a subsequent import can make the module visible in the
                # handler; its implicit del clears that new binding on exit.
                x.nexcs = len(self.excs)
                self.mstore('bool', 'false', self.imp_flag(x.imported, True))
            up = self.handler
            hu = ""
            if h.s != "" and (x.imported != "" or self.unbinds(h.s)) and up != "":
                # an exception that leaves the clause unbinds its name too, where something may
                # read it after (CPython deletes it in a finally block of its own): the clause
                # has a landing block of its own, which unbinds the name and throws again (an
                # imported module's code is in a landing block's region, see function)
                hu = self.label()
                self.handler = hu
                self.place(self.label())
            self.exits.append(x)
            self.excs.append(e)
            if pattern and not vals[j] and h.kids[0].kind == "name" and h.kids[0].s == "StopIteration":
                sb.stopvar = h.s  # (the clause that names StopIteration: coroutines.stop_pattern)
            self.stmts(h.kids[1].kids)
            sb.stopvar = stopped[3]
            self.excs.pop()
            self.exits.pop()
            if not self.term:
                self.exc_back(old)
                self.unbind(x)
                live = True
                ends.append(self.narrowed)
                self.br(done)
            self.handler = up
            if hu != "":
                ue = self.landing(hu, slot, mark)
                self.unbind(x)
                self.throw(ue)
            if len(self.shadows) > 0 and self.shadows[-1][0] == h.s:
                self.unshadow()
            if sets[j] == "":
                nxt = ""
                break  # (it catches everything: the clauses after it never run)
            self.place(nxt)
        if nxt != "":
            self.throw(e)
    if hasfin:
        self.exits.pop()
        self.handler = outer
        e = self.landing(hf, slot, mark)
        if fx.entry != "":
            # (the exception goes on after the finally block, from a slot of its own)
            sl = self.alloca("exc", "")
            self.mstore('%ptr', e.v, sl)
            self.mstore('int', f'{len(fx.conts)}', fx.sel)
            fx.conts.append(self.label())
            self.br(fx.entry)
            self.place(fx.conts[-1])
            self.throw(Val(self.mload('exc', sl), "exc"))
        else:
            self.exits.append(Exit("handler", old, outer))  # (a break or return in F drops the exception)
            self.excs.append(e)
            self.narrowed = dict(fst)
            self.stmts(fin)
            self.excs.pop()
            self.exits.pop()
            if not self.term:
                self.throw(e)
    sb.stopslot = stopped[1]
    sb.stoptype = stopped[2]
    sb.stopid = stopped[4]
    self.handler = outer
    self.branch -= 1
    if live and fx.entry != "":
        self.place(done)
        self.mstore('int', f'{len(fx.conts)}', fx.sel)
        fx.conts.append(self.label())
        self.br(fx.entry)
    if fx.entry != "":
        # the finally block, once: the exception being handled is the one in flight on the way
        # out of an exception (a bare raise raises it: pys_reraise), else the one before the
        # statement, which a break or return in it restores; then each way out goes on
        self.place(fx.entry)
        self.exits.append(Exit("handler", old, outer))
        self.excs.append(Val("", "exc"))
        self.branch += 1
        self.narrowed = dict(fst)  # (each way in: fst holds on all of them)
        self.stmts(fin)
        self.branch -= 1
        self.excs.pop()
        self.exits.pop()
        disp = self.label()
        self.place(disp)
        ksel = self.mload('int', fx.sel)
        for j in range(len(fx.conts) - 1):
            nx = self.label()
            self.cbr(self.num_cmp('==', Val(ksel, "int"), Val(str(j), "int")).v, fx.conts[j], nx)
            self.place(nx)
        self.br(fx.conts[-1])
        if live:
            self.place(fx.conts[-1])
    elif live:
        self.place(done)
        self.narrowed = meet(ends)
        self.stmts(fin)
    if not live:
        self.narrowed = {}  # (no code follows)

def gen_assert_fails(self, n: Node) -> None:
    # the AssertionError of assert statement n, whose test is false: with its message
    v = self.expr(n.kids[1], "") if len(n.kids) > 1 else Val(self.sconst(""), "str")
    if self.eh and v.t != "str":
        self.throw(self.exc_value("AssertionError", [v]))  # (repr(e) shows the repr of v)
    else:
        self.raise_("AssertionError", self.to_str(v).v)

def gen_unnarrowed(self, bodies: list[list[Node]]) -> dict[str, str]:
    # a copy of narrowed without the names that the code of bodies binds or deletes (a def or
    # class statement binds its name): what holds wherever an exception may come from in them.
    # No attribute path's fact does (its key has a "."): what stored the attribute before the
    # raise may be in a branch that ends there, whose stores the code after that branch does not
    # follow (unions.py's path_undo). A closure's variable that its owner may bind again, where
    # the code may call or yield (cell_void), has its stale type there (specs.py's STALE)
    out: dict[str, str] = {}
    if len(self.narrowed) > 0:
        names: dict[str, bool] = {}
        for b in bodies:
            collect(b, names)
            deleted(b, names, True)
        yields = len(self.fn.build.cellyield) > 0 and len([st for b in bodies for st in b if has_kind(st, "yield") or suspends(st)]) > 0
        for nm in self.narrowed:
            if nm not in names and "." not in nm and not (nm.startswith(HELD) and nm[len(HELD) :] in names):
                if nm in self.fn.build.cellcall or (yields and nm in self.fn.build.cellyield):
                    out[STALE + nm] = self.narrowed[nm]
                else:
                    out[nm] = self.narrowed[nm]
    return out

def gen_clause_or(self, t: Node) -> Node:
    # except A or B: the class that the clause's expression gives where each operand names an
    # exception class (a class is true: A for or, B for and), as CPython evaluates it
    todo = [t]
    while len(todo) > 0:
        c = todo.pop()
        if c.kind == "boolop":
            todo += c.kids
        elif not self.exc_classes(c):
            return t
    while t.kind == "boolop":
        t = t.kids[0] if t.s == "or" else t.kids[1]
    return t

def gen_catches(self, h: Node) -> str:
    # the classes except clause h catches: "" for every one (a bare except, BaseException), else
    # "\1A\1B\1" (pys_exc_in): the exception classes, builtin or the program's, deriving
    # from those it names (a class of the program by its qualified name, its ExcClass's)
    self.line = h.line
    return self.catch_set(h.kids[0])

def gen_exc_classes(self, t: Node) -> bool:
    # does t, isinstance's second argument, name exception classes only (a name, or a tuple of names)
    for c in t.kids if t.kind == "tuple" else [t]:
        if c.kind != "name" or self.bound(c.s) and not (c.s in self.classes and self.classes[c.s].exc != ""):
            return False
        if not is_excname(c.s) and c.s not in self.classes:
            return False
    return True

def gen_exc_overlap(self, a: str, b: str) -> bool:
    # may an exception be of both classes a and b, of which neither derives from the other: a
    # class of the program whose two exception bases reach both derives from both
    for k in self.classes.values():
        if k.exc != "" and self.derives(k.name, a) and self.derives(k.name, b):
            return True
    return False

def gen_exc_isinst(self, v: Val, t: Node) -> Val:
    # isinstance(v, t) of an exception (or an exception object, which may be None), t naming
    # exception classes: decided by v's class where its type decides it, else by its ExcClass
    names = t.kids if t.kind == "tuple" else [t]
    if v.t != "exc":
        yes = False
        maybe = False
        for c in names:
            yes = yes or self.derives(v.t, c.s)
            maybe = maybe or self.derives(c.s, v.t) or self.exc_overlap(v.t, c.s)
        if yes or not maybe:
            return Val(self.ptr_cmp('!=', v, Val('null', 'None')).v if yes and v.v not in self.nn else "true" if yes else "false", "bool")
    sets = self.catch_set(t)
    if v.t == "exc":
        return Val("true" if sets == "" else self.exc_match(v, sets), "bool")
    e0 = self.cur
    l1 = self.label()
    l2 = self.label()
    self.cbr(self.isnull(v), l2, l1)
    self.place(l1)
    r = self.exc_match(Val(self.rt("pys_exc_user", "ptr", [f"ptr {v.v}"]), "exc"), sets)
    e1 = self.cur
    self.br(l2)
    self.place(l2)
    ph = Ins("phi", "bool", "")
    self.incoming(ph, "false", e0)
    self.incoming(ph, r, e1)
    return Val(self.phi(ph), "bool")

def gen_catch_item(self, c: Node) -> Node:
    # item c of an except clause as catch_set reads it: builtins.X and os.error as the names of
    # their classes, the frozen-instance error by its own name
    if c.kind == "attr" and (self.dotted(c) == "builtins." + c.s or self.dotted(c) == "os.error"):
        c = mk("name", "OSError" if c.s == "error" else c.s, c.line, [])  # (builtins.ValueError, os.error)
    if self.dotted(c) == FROZENERR or (c.kind == "name" and c.s not in self.ltype and c.s not in self.gtypes and self.imported(c.s) == FROZENERR):
        c = mk("name", FROZENERR, c.line, [])
    return c

def gen_catch_named(self, c: Node) -> bool:
    # is item c of an except clause (as catch_item reads it) a name that catch_set takes: not a
    # variable, a function or another expression, whose value catch_values tests at run time
    return c.kind == "name" and c.s not in self.ltype and c.s not in self.gtypes and c.s not in self.funcs and c.s not in self.assigned

def gen_catch_values(self, t: Node) -> bool:
    # does except clause expression t hold its classes in values, which CPython tests when an
    # exception gets to the clause (try_): an item that catch_set refuses (a variable, a field or
    # a call), each such item of a class object's type, or a flat tuple as the whole expression
    # (exc_strict: never None, for which CPython raises TypeError before testing any), the other
    # items exception classes named. Else catch_set gives its error, as before
    if t.kind == "omit":
        return False
    cs = t.kids if t.kind == "tuple" else [t]
    named: list[Node] = []
    for c in cs:
        if c.kind == "starred":
            return False
        if self.catch_named(self.catch_item(c)):
            named.append(c)
            continue
        ct = self.dry(c)
        if is_opt(ct) and self.exc_strict(unopt(ct)):
            self.err("an except clause's class object may be None, for which CPython raises TypeError: test that it is not None before the try statement")
        if is_tuple(ct) and (t.kind == "tuple" or not self.exc_strict(ct)):
            self.err("an except clause needs exception classes or a flat tuple of exception classes")
        if not self.exc_strict(ct):
            return False
    if len(named) == len(cs):
        return False  # (names alone: catch_set's)
    for c in named:
        self.catch_set(c)  # (its errors for a name that is no exception class)
    return True

def gen_exc_strict(self, t: str) -> bool:
    # is t a non-optional class object's type, or a flat tuple's of such items
    if is_tuple(t):
        return len(targs(t)) > 0 and len([x for x in targs(t) if x != "exctype"]) == 0
    return t == "exctype"

def gen_catch_test(self, e: Val, t: Node) -> Val:
    # An except clause evaluates its entire expression, then validates every class before
    # matching any. exctype may hold NoneType's class object (type of an optional exception),
    # which is a valid isinstance argument but an invalid handler, even after a matching class.
    bs = [self.expr(x, "") for x in t.kids] if t.kind == "tuple" else [self.expr(t, "")]
    cs: list[Val] = []
    for b in bs:
        cs += [self.tget(b, i) for i in range(len(targs(b.t)))] if is_tuple(b.t) else [b]
    base = self.exc_class_value("BaseException")
    for c in cs:
        self.guard(self.scalar('xor', [self.exc_sub(c, base), Val('true', 'bool')]),
                   "TypeError: catching classes that do not inherit from BaseException is not allowed")
    return self.exc_any(e, cs, "isinstance")

def gen_catch_set(self, t: Node) -> str:
    # the classes that t, the classes an except clause names, catches (catches)
    names: list[str] = []
    for c in t.kids if t.kind == "tuple" else [t] if t.kind != "omit" else t.kids:
        c = self.catch_item(c)
        if not self.catch_named(c):
            self.err("an except clause needs exception classes: a name, or a tuple of names")
        if c.s in self.unsupported:
            self.err(self.unsupported[c.s])
        if c.s in self.taliases:
            self.err(f"type alias '{short(c.s)}' cannot be used as a value (only annotations may name it)")
        if c.s in self.classes and self.classes[c.s].exc == "":
            self.err("catching classes that do not inherit from BaseException is not allowed")
        if c.s in self.classes and self.classes[c.s].hook != "":
            # (an imported module's class with a hook Pystachy never calls: an error where the program
            # uses it, catching it too; one bad otherwise, by its fields, may still be caught)
            self.err(self.classes[c.s].hook)
        if c.s in self.classes:
            names.append(c.s)
            continue
        x = "OSError" if c.s == "IOError" or c.s == "EnvironmentError" else c.s
        if x not in EXCBASES:
            self.err(f"name '{short(c.s)}' is not defined" if c.s not in PYBUILTINS else "catching classes that do not inherit from BaseException is not allowed")
        names.append(x)
    if t.kind == "tuple" and len(names) == 0:
        return "\x01\x01"  # (an empty tuple catches nothing)
    if len(names) == 0 or "BaseException" in names:
        return ""
    out: list[str] = []
    for k in EXCBASES:
        if k == FROZENERR and not self.hasfrozen:
            continue  # (no object of the program can raise it)
        for b in names:
            if b in EXCBASES and exc_derives(k, b):
                out.append(k)
                break
    for k in self.classes:
        for b in names:
            if self.classes[k].exc != "" and self.derives(k, b):
                out.append(k)
                break
    return "\x01" + "\x01".join(out) + "\x01"

def gen_as_type(self, h: Node) -> str:
    # the type of the name except clause h binds: the nearest exception class of the program
    # that every class it names derives from (the name is the exception's object), else exc
    t = h.kids[0]
    cs = t.kids if t.kind == "tuple" else [t]
    c = cs[0].s if t.kind != "omit" and len(cs) > 0 else ""
    while c in self.classes:
        ok = True
        for x in cs:
            ok = ok and self.derives(x.s, c)
        if ok:
            return c
        c = self.classes[c].base
    return "exc"

def gen_bind_as(self, name: str, e: Val, t: str, h: Node | None = None) -> None:
    # except ... as name: name is exception e, or its object (of class t of the program). Where
    # name has another type, or no type yet but another binding in its scope (which may give it
    # one), it gets a variable of its own for the clause (the end of which unbinds both, see
    # unbind, as CPython deletes the name). Not a module's global that a function reads, which
    # would not see the exception
    v = e if t == "exc" else Val(self.rt("pys_exc_obj", "ptr", [f"ptr {e.v}"], t=t), t)
    self.nn[v.v] = True
    had = self.ltype[name] if name in self.ltype else self.gtypes[name] if self.is_global(name) and name in self.gtypes else ""
    other = False
    if had == "":
        names = self.fn.build.otherbinds
        if names is None:
            names = {}
            node = self.curfn.node
            other_bindings(node.kids if node.kind == "block" else node.kids[2].kids, names)
            self.fn.build.otherbinds = names
        other = name in names
    if (had != "" and had != t) or other:
        f = self.global_reader(name) if self.modlevel else ""
        if f != "":
            self.err(f"except ... as {short(name)} is not supported here: the module's global '{short(name)}' has another type, so the clause binds a variable of its own, which {f}() would not see (use another name)")
        # (nor a lambda or a generator expression of module code that reads the global where it
        # runs, which clause h's handler may call or iterate: clause_reader)
        node = self.curfn.node
        w = clause_reader(node.kids if node.kind == "block" else [], h, name) if self.modlevel and h is not None else ""
        if w != "":
            who = w if w.startswith("the ") else short(w[:-2]) + "()" if w.endswith("()") else "the generator expression in " + short(w)
            self.err(f"except ... as {short(name)} is not supported here: the module's global '{short(name)}' has another type, so the clause binds a variable of its own, which {who} would not see (use another name)")
        self.shadows.append([name, self.ltype.get(name, ""), self.lreg.get(name, ""), self.lflag.get(name, "")])
        if name in self.lflag:
            del self.lflag[name]
        if name in self.cells:
            # (a variable that a stored generator expression reads late is in a cell, whose type
            # is the variable's: the clause's variable is a slot of its own, FnBuild.delflags)
            cell = self.cells.pop(name)
            self.alloca(t, name)
            self.cells[name] = cell
        else:
            self.alloca(t, name)
    self.store_name(name, v)

def gen_global_reader(self, name: str) -> str:
    # a function or method of the program that reads module global name, or ""
    fs = list(self.funcs.values())
    for ci in self.classes.values():
        fs += list(ci.methods.values())
    for f in fs:
        if f.mod != owner(name) or f.node.kind != "def" or name in f.params:
            continue
        if f.pending and name == f.orig.kids[0].kids[0].s:
            continue  # its shared body still spells the implicit class binding as cls
        body = f.node.kids[2].kids
        decl: dict[str, bool] = {}
        globals_in(body, decl)
        if name in decl or not (binds_other(body, name) or binds_as(body, name)):
            for st in body:
                if reads(st, name):
                    return short(f.name)
    return ""

def gen_unbinds(self, name: str) -> bool:
    # does unbind(name) clear an "is assigned" flag (a read that may follow tests it)
    if name in self.ltype and name in self.lflag or name not in self.ltype and name in self.gflag:
        return True
    for s in self.shadows:
        if s[0] == name and (s[3] != "" or (s[1] == "" and name in self.gflag)):
            return True
    return False

def gen_unshadow(self) -> None:
    # the end of the except clause whose name has a variable of its own (bind_as): the name is the other again
    s = self.shadows.pop()
    if s[1] == "":
        del self.ltype[s[0]]
        del self.lreg[s[0]]
    else:
        self.ltype[s[0]] = s[1]
        self.lreg[s[0]] = s[2]
    if s[3] != "":
        self.lflag[s[0]] = s[3]
    elif s[0] in self.lflag:
        del self.lflag[s[0]]

def gen_landing(self, l: str, slot: str, mark: Val) -> Val:
    # landing block l of a try statement, where an exception comes through the unwinder: its
    # landing op stores the exception in slot, as a raise in this function that goes there does
    # (see eh_ir), and both go on to the code after it, which takes the exception up: the
    # unwind actions since the try's mark run, and it becomes the exception being handled
    j = self.label()
    self.place(l)
    i = Ins("landing", "exc", "")
    i.a = [Val(slot, "%addr")]
    i.b = [j]
    self.put(i, 2)
    self.term = True
    self.place(j)
    x = self.mload('exc', slot)
    if not self.rtmode:
        active = self.mload("int", self.fn.gdepth) if self.fn.gdepth != "" else self.fn.rdepth
        self.fn.landed = self.fn.landed or self.fn.gdepth == ""
        self.rt("pys_recursion_restore", "void", [f"i64 {active}"])
    if self.fn.gbase != "":
        # (a generator's marks are relative to the depth of the unwind actions where it was
        # last resumed, which its consumer may have changed since: gen_enter)
        mark = Val(self.scalar('add', [mark, Val(self.mload('int', self.fn.gbase), 'int')]), "int")
    return Val(self.rt("pys_exc_begin", "ptr", [f"ptr {x}", f"i64 {mark.v}"]), "exc")

def gen_exc_match(self, e: Val, names: str) -> str:
    # does exception e belong to the classes names ("\1A\1B\1")
    i = Ins("exc.match", "bool", "")
    i.a = [e, Val(self.sconst(names), "str")]
    self.runtime("pys_exc_in")
    self.put(i, 2)
    return tmpname(i.r[1])

def gen_unbind(self, x: Exit) -> None:
    # the end of except ... as name: name is unbound, as after del name (but nothing is read),
    # and so are the variables of that name around it (bind_as)
    name = x.name
    if x.imported != "":
        self.mstore('bool', 'false', self.imp_flag(x.imported, True))
    if name in self.ltype and self.lflag.get(name, "") == self.fn.build.delflags.get(name, "-"):
        self.mem_store(Val(self.lflag[name], "&bool"), Val("false", "bool"))  # (its cell's flag)
    elif name in self.ltype and name in self.lflag:
        self.mstore('bool', 'false', self.lflag[name])
    elif name != "" and name not in self.ltype and name in self.gflag:
        self.mstore('bool', 'false', f'@g.{name}.def')
    for s in self.shadows:
        if s[0] == name and s[3] != "" and s[3] == self.fn.build.delflags.get(name, "-"):
            self.mem_store(Val(s[3], "&bool"), Val("false", "bool"))  # (its cell's flag)
        elif s[0] == name and s[3] != "":
            self.mstore('bool', 'false', s[3])
        elif s[0] == name and s[1] == "" and name in self.gflag:
            self.mstore('bool', 'false', f'@g.{name}.def')
        if s[0] == name and s[2] != "":
            self.fn.unkept[s[2]] = True  # (keep_bindings)
    self.unkept(name)


def gen_unkept(self, name: str) -> None:
    # del name, or the end of except ... as name: its slot, and its identity box's, still hold what
    # they held, so keep_bindings keeps neither (the flag that a read tests is all that unbinds it)
    if name in self.lreg:
        self.fn.unkept[self.lreg[name]] = True
    if name in self.idbox:
        self.fn.unkept[self.idbox[name]] = True

def gen_exc_args(self, e: Node) -> list[Node]:
    # the arguments of raise E / raise E(args), checking that E is a builtin exception
    if e.kind == "call" and e.kids[0].kind == "name":
        name = e.kids[0].s
        args = e.kids[1:]
    elif e.kind == "name":
        name = e.s
        args = []
    else:
        self.err("raise needs an exception class or a call of one, such as raise ValueError(msg)")
    if name in self.ltype or name in self.gtypes or name in self.funcs:
        self.err("exceptions must derive from BaseException: raise needs an exception class or a call of one")
    if name not in EXCEPTIONS:
        self.err(f"name '{name}' is not defined")
    if EXCEPTIONS[name] == "-":
        self.err(f"raising {name} is not supported")
    self.exc_kw(name, args, name + "()")
    npos = 0
    for a in args:
        npos += 1 if a.kind != "kw" else 0
    if EXCEPTIONS[name] == "u" and (npos != 5 or len([a for a in args if a.kind == "starred"]) > 0):
        self.err(f"function takes exactly 5 arguments ({npos} given)")  # (CPython's TypeError)
    oe = exc_base_of(name, "OSError")
    if npos > 1 and EXCEPTIONS[name] != "" and EXCEPTIONS[name] != "u" and not (oe and npos <= 3):
        self.err(f"{name}() with more than {'three arguments' if oe else 'one argument'} is not supported")
    return args

def gen_exc_kw(self, c: str, args: list[Node], what: str) -> None:
    # the keyword arguments of a call of builtin exception class c (or of its __init__, what):
    # those CPython's takes (an ImportError's name and path, ...), which set attributes that
    # only CPython reads (exc_vals evaluates and drops them)
    ok = (EXCKW["ImportError"] if exc_base_of(c, "ImportError") else EXCKW["AttributeError"] if exc_base_of(c, "AttributeError")
          else EXCKW["NameError"] if exc_base_of(c, "NameError") else "").split()
    for a in args:
        if a.kind == "kw" and len(ok) == 0:
            self.err(f"{what} takes no keyword arguments")
        if a.kind == "kw" and a.s not in ok:
            self.err(f"{what} got an unexpected keyword argument '{a.s}'")

def gen_exc_vals(self, args: list[Node], name: str = "") -> list[Val]:
    # the positional arguments of a call of builtin exception class name, its keyword arguments
    # evaluated in order too (exc_kw)
    vals: list[Val] = []
    for a in args:
        if a.kind == "kw":
            self.expr(a.kids[0], "")
        elif a.kind == "starred" and (a.kids[0].kind == "list" or a.kids[0].kind == "tuple") and len([x for x in a.kids[0].kids if x.kind == "starred"]) == 0:
            for x in a.kids[0].kids:
                vals.append(self.expr(x, ""))  # (*[a, b] of a display: its items)
        elif a.kind == "starred":
            v = self.unwrap(self.expr(a.kids[0], ""), f"TypeError: {name + '() argument' if name != '' else 'Value'} after * must be an iterable, not NoneType")
            if not is_tuple(v.t):
                self.err(f"unpacking a {typestr(v.t)} into the arguments of an exception is not supported (a tuple's items are)")
            for i in range(len(targs(v.t))):
                vals.append(self.tget(v, i))
        else:
            vals.append(self.expr(a, ""))
    return vals

def gen_exc_class(self, e: Node) -> str:
    # the class that e, the exception of a raise statement, names or calls: a builtin exception
    # class (EXCEPTIONS) or a class of the program; "" for any other expression (a variable,
    # a call of a function), whose value is the exception
    c = e.kids[0] if e.kind == "call" else e
    if c.kind != "name" or c.s in self.funcs or c.s in self.ltype or c.s in self.gtypes or self.unbound_local(c.s):
        return ""  # (a local the function assigns further on: reading it is the error, see read_ahead)
    return c.s if c.s in self.classes or c.s in EXCEPTIONS else ""

def gen_cause_value(self, c: Node) -> Val:
    # raise ... from c: c's value, which CPython evaluates before it calls the raised class (a
    # class of the program named is only looked up, Val("", k): cause() calls it, after the raised
    # class; a builtin class's exception is made here, which no code of the program sees)
    if c.kind == "None":
        return Val("", "")
    k = self.exc_class(c)
    if k == "" or k in self.classes:
        return self.exc_value_of(c, k, False)
    name = c.kids[0].s if c.kind == "call" else c.s
    vals = self.exc_vals(self.exc_args(c), c.kids[0].s if c.kind == "call" else "")
    if not self.causeread or not self.eh or name == "SystemExit":
        return Val("", "")
    return self.exc_value("OSError" if name == "IOError" or name == "EnvironmentError" else name, vals)

def gen_cause(self, c: Node, v: Val) -> Val:
    # raise ... from c, of c's value v (cause_value), after the raised class is called: checked (an
    # exception class, a call of one, an exception or None: else CPython's TypeError is raised
    # instead), and a class called; the exception it makes, the raised exception's __cause__, is
    # returned where the program reads that (Gen.causeread), else only a traceback would show it
    # (Val("", ""): none)
    if c.kind == "None":
        return Val("", "")
    k = self.exc_class(c)
    if k == "" or k in self.classes:
        if v.v == "" and k != "":
            v = self.exc_object(k, [])  # (a class of the program named: called now)
        if unopt(v.t) == "exctype" and is_opt(v.t):
            # (a class object that may be None: None is no cause, as from None; a class, an
            # object of it, as below)
            e0 = self.cur
            l1 = self.label()
            l2 = self.label()
            self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, l2, l1)
            self.place(l1)
            made = self.exc_call(Val(v.v, "exctype"), [], 16)
            e1 = self.cur
            self.br(l2)
            self.place(l2)
            ph = Ins("phi", "opt[exc]", "")
            self.incoming(ph, "null", e0)
            self.incoming(ph, made.v, e1)
            v = Val(self.phi(ph), "opt[exc]")
        elif unopt(v.t) == "exctype":
            v = self.exc_call(v, [], 16)  # (from C of a class object C: an object of its class, C())
        if v.t != "exc" and v.t != "opt[exc]" and v.t != "None" and not (v.t in self.classes and self.classes[v.t].exc != ""):
            self.raise_("TypeError", self.sconst("exception causes must derive from BaseException"))
            self.place(self.label())  # (what follows, the raise itself, is never reached)
            return Val("", "")
        if self.causeread and v.t in self.classes:
            return self.exc_of(v)
        return v if self.causeread and (v.t == "exc" or v.t == "opt[exc]") else Val("", "")  # (an exception, or None: no cause)
    return v  # (a builtin class's exception, which cause_value made)

def gen_exc_value_of(self, e: Node, k: str, make: bool = True) -> Val:
    # the value of e, the exception of a raise statement, unless it is a builtin exception class
    # or a call of one: a class of the program k (or a call of it) makes an object of it, a class
    # named only where make (else it is looked up, Val("", k), and the raise calls it later)
    if k == "":
        return self.expr(e, "")
    if self.classes[k].exc == "":
        self.err(f"'{short(k)}' is not an exception class: exceptions must derive from BaseException")
    self.class_ready(e.kids[0] if e.kind == "call" else e)  # (looked up first, as a call of it does)
    if not make and e.kind != "call":
        return Val("", k)
    return self.exc_object(k, e.kids[1:] if e.kind == "call" else [])

def gen_raise_stmt(self, n: Node) -> None:
    # raise E(args) [from C]: CPython's last traceback line, "E: str(arg)" (KeyError: repr(arg);
    # several arguments: their tuple's repr); SystemExit ends the program like sys.exit. In a
    # program that has try or with, it throws the exception CPython makes (exc_value), which the
    # program ends with as before if nothing catches it
    if len(n.kids) == 0:
        # a bare raise: the exception the except clause around it handles, or else the one
        # being handled where it runs (in a function an except clause calls)
        if len(self.excs) > 0 and self.excs[-1].v != "":
            self.throw(self.excs[-1])
        elif self.eh:
            self.rt("pys_reraise", "void", [])
            self.unreachable()
        else:
            self.raise_("RuntimeError", self.sconst("No active exception to reraise"))
        return
    e = n.kids[0]
    k = self.exc_class(e)
    if self.curfn.gen and not self.eh and k != "" and (exc_derives(k, "StopIteration") if k not in self.classes else self.derives(k, "StopIteration")):
        # (PEP 479: a StopIteration that leaves a generator is a RuntimeError; with exceptions
        # off, nothing in the generator can catch it first)
        if k in self.classes:
            self.exc_value_of(e, k)
        else:
            self.exc_vals(self.exc_args(e), k)
        self.raise_("RuntimeError", self.sconst(("coroutine" if self.curfn.aio else "generator") + " raised StopIteration"))
        return
    if k == "" or k in self.classes:
        # e's value and then the cause's, and only then are their classes called and checked, as
        # CPython's raise does: raise E from f() calls f() before E
        v = self.exc_value_of(e, k, len(n.kids) < 2)
        cv = self.cause_value(n.kids[1]) if len(n.kids) > 1 else Val("", "")
        if v.v == "" and k != "":
            v = self.exc_object(k, [])  # (a class of the program named)
        if unopt(v.t) == "exctype":
            # raise C of a class object C: an object of its class, C()
            if is_opt(v.t):
                self.guard(self.ptr_cmp('==', v, Val('null', 'None')).v, "TypeError: exceptions must derive from BaseException")
                v = Val(v.v, "exctype")
            v = self.exc_call(v, [], 8)
        if v.t in self.classes and self.classes[v.t].exc != "":
            v = self.exc_of(v, n.line in LOCALRAISE and len(n.kids) == 1)
        if v.t == "opt[exc]":
            # (an exception or None, as __exit__ takes it: raise None is CPython's TypeError)
            self.guard(self.ptr_cmp('==', v, Val('null', 'None')).v, "TypeError: exceptions must derive from BaseException")
            v = Val(v.v, "exc")
        if v.t != "exc":
            self.err("exceptions must derive from BaseException: raise needs an exception class or a call of one")
        if len(n.kids) > 1:
            cv = self.cause(n.kids[1], cv)
            if cv.v != "":
                self.rt("pys_exc_setcause", "void", [f"ptr {v.v}", f"ptr {cv.v}"])
        self.throw(v)
        return
    name = e.kids[0].s if e.kind == "call" else e.s
    vals = self.exc_vals(self.exc_args(e), name)
    cause = Val("", "")
    if len(n.kids) > 1:
        cause = self.cause(n.kids[1], self.cause_value(n.kids[1]))
    if n.s == "init":
        # a module's raise of ImportError at its top level (Loader.init_raise()): under an optional
        # import (a "guard" in a uimport) the module returns, not imported, so that the importer's
        # handler runs and a later import runs its code again (its guard flag, named apart from
        # a submodule named guard as the done flag is: Gen.function_body)
        g = self.curfn.ll + "$guard"
        self.global_var(g, "bool")
        l1 = self.label()
        l2 = self.label()
        self.cbr(self.mload('bool', g), l1, l2)
        self.place(l1)
        self.mstore('bool', 'false', f'{self.curfn.ll}$done')
        self.ret_(Val("null", "None"))
        self.place(l2)
    if name == "SystemExit":
        self.exit_(vals, False)
        return
    if self.eh:
        xv = self.exc_value("OSError" if name == "IOError" or name == "EnvironmentError" else name, vals)
        if cause.v != "":
            self.rt("pys_exc_setcause", "void", [f"ptr {xv.v}", f"ptr {cause.v}"])
        self.throw(xv)
        return
    if name == "SyntaxError" or name == "IndentationError" or name == "TabError":
        # CPython's traceback takes str(e), which is str(msg), then prints "E: " and str(msg or
        # "<no detail available>"), the ": " even before an empty str(msg), which pys_raise leaves
        # out: the raise op's kind operand is then that whole line, and its message empty
        if len(vals) == 1:
            self.to_str(vals[0])
            l1 = self.label()
            l2 = self.label()
            self.cbr(self.truth(vals[0]), l1, l2)
            self.place(l1)
            line = self.rt("pys_str_add", "ptr", [f"ptr {self.sconst(name + ': ')}", f"ptr {self.to_str(vals[0]).v}"])
            self.raise_(name, self.sconst(""), line)
            self.place(l2)
        self.raise_(name, self.sconst("<no detail available>"))
        return
    name = "OSError" if name == "IOError" or name == "EnvironmentError" else name
    if len(vals) > 1 and exc_base_of(name, "OSError"):
        oe = self.os_error(name, vals)
        self.raise_(name, oe[1], oe[0])
        return
    if EXCEPTIONS[name] == "u":
        self.raise_(name, self.unicode_error(name, vals)[0])
        return
    if len(vals) > 1:
        msg = self.repr(self.tuple_(vals)).v
    elif len(vals) == 1:
        msg = (self.repr(vals[0]) if name == "KeyError" else self.to_str(vals[0])).v
    else:
        msg = self.sconst("")
    gen_raise_op(self, name, msg)  # (the program's own raise: no stub to list, check --stubs)

def gen_os_error(self, name: str, vals: list[Val]) -> list[str]:
    # OSError(errno, strerror[, filename]) of builtin class name, as CPython's makes it: str(e)
    # "[Errno n] strerror" (then ": " and repr(filename), unless it is None), args (errno,
    # strerror) (and None), of the subclass the errno names where name is OSError itself.
    # Gives its kind, str(e) and what repr(e) shows between its parentheses
    no = vals[0]
    kind = self.sconst(name) if name in EXCBASES else ""  # (an exception class of the program's is its own)
    if name == "OSError" and (no.t == "int" or no.t == "bool" or no.t == BIG):
        kind = self.rt("pys_exc_errcls", "ptr", [f"i64 {self.big_status(no).v}"])  # (past 64 bits, no errno's: bigints.py)
    elif name == "OSError" and is_sopt(no.t) and (unopt(no.t) == "int" or unopt(no.t) == "bool" or no.t == BIGOPT):
        # (an errno that may be None: OSError itself if it is)
        l1 = self.label()
        l2 = self.label()
        l3 = self.label()
        self.cbr(self.isnull(no), l1, l2)
        self.place(l1)
        self.br(l3)
        self.place(l2)
        k = self.rt("pys_exc_errcls", "ptr", [f"i64 {self.big_status(self.deref(no)).v}"])
        b2 = self.cur
        self.br(l3)
        self.place(l3)
        ph = Ins("phi", "str", "")
        self.incoming(ph, kind, l1)
        self.incoming(ph, k, b2)
        kind = self.phi(ph)
    msg = self.cat(Val(self.sconst("[Errno "), "str"), self.to_str(no))
    msg = self.cat(self.cat(msg, Val(self.sconst("] "), "str")), self.to_str(vals[1]))
    args = self.cat(self.cat(self.repr(no), Val(self.sconst(", "), "str")), self.repr(vals[1]))
    if len(vals) == 3 and vals[2].t == "None":
        args = self.cat(args, Val(self.sconst(", None"), "str"))
    elif len(vals) == 3 and is_opt(vals[2].t):
        # (a filename that may be None: in args if it is, else in str(e))
        nn = self.isnull(vals[2])
        na = self.cat(args, Val(self.sconst(", None"), "str"))
        fm = self.cat(self.cat(msg, Val(self.sconst(": "), "str")), self.repr(vals[2]))
        args = Val(self.select(nn, na, args), "str")
        msg = Val(self.select(nn, msg, fm), "str")
    elif len(vals) == 3:
        msg = self.cat(self.cat(msg, Val(self.sconst(": "), "str")), self.repr(vals[2]))
    return [kind, msg.v, args.v]

def gen_unicode_error(self, name: str, vals: list[Val]) -> list[str]:
    # UnicodeDecodeError(encoding, object, start, end, reason) or UnicodeEncodeError(...) of the
    # types CPython's constructor takes (a bytes object, or a str): str(e), which names the byte or
    # character at start, or the range to end, as CPython's does, and what repr(e) shows between
    # its parentheses
    dec = name == "UnicodeDecodeError"
    want = ["str", "bytes" if dec else "str", "int", "int", "str"]
    for i in range(5):
        # (CPython's TypeErrors)
        if ("int" if vals[i].t == "bool" or vals[i].t == BIG else vals[i].t) == want[i]:
            continue
        if i == 1 and dec:
            self.err(f"a bytes-like object is required, not '{tname(vals[i].t)}'")
        if i == 2 or i == 3:
            self.err(f"'{tname(vals[i].t)}' object cannot be interpreted as an integer")
        self.err(f"argument {i + 1} must be {want[i]}, not {tname(vals[i].t)}")
    bounds: list[Val] = []
    for i in [2, 3]:
        v = vals[i]
        if v.t == BIG:
            self.guard(self.scalar("xor", [Val(self.big_fits([v]), "bool"), Val("true", "bool")]),
                       "OverflowError: Python int too large to convert to C ssize_t")
            bounds.append(self.big_lo(v))
        else:
            bounds.append(self.as_int(v))
    msg = self.rt("pys_unicode_error_str", "ptr", [f"i64 {1 if dec else 0}", f"ptr {vals[0].v}", f"ptr {vals[1].v}",
                                                   f"i64 {bounds[0].v}", f"i64 {bounds[1].v}", f"ptr {vals[4].v}"])
    args = self.rt("pys_str_slice", "ptr", [f"ptr {self.repr(self.tuple_(vals)).v}", "i64 1", "i64 -1"])
    return [msg, args]

def gen_exc_str_args(self, msg: str) -> str:
    # what repr(e) shows between its parentheses for one str argument, msg: null, the repr of
    # str(e), but for an empty str '', which repr(ValueError("")) shows and an exception without
    # arguments (an empty str(e) too, and null) does not: decided where msg is a constant
    if msg.startswith("@s."):
        return self.sconst("''") if self.strvals[int(msg[3:])] == "" else "null"
    empty = self.num_cmp('==', Val(self.mload('int', msg), "int"), Val("0", "int"))  # (its length in bytes)
    return self.select(empty.v, Val(self.sconst("''"), "str"), Val("null", "str"))

def gen_exc_value(self, name: str, vals: list[Val]) -> Val:
    # the exception name(*vals) of a builtin class name (pys_exc_new): str(e), and what repr(e)
    # shows between its parentheses (null: the repr of str(e), as for one str argument)
    args = "null"
    detail = ""
    if name == "SyntaxError" or name == "IndentationError" or name == "TabError":
        # str(e) is str(msg) ("None" without), but its traceback shows "E: " and str(msg or
        # "<no detail available>")
        msg = self.to_str(vals[0]).v if len(vals) == 1 else self.sconst("None")
        no = Val(self.sconst("<no detail available>"), "str")
        detail = self.select(self.truth(vals[0]), Val(msg, "str"), no) if len(vals) == 1 else no.v
        if len(vals) == 0:
            args = self.sconst("")
        elif vals[0].t != "str":
            args = self.repr(vals[0]).v
        else:
            args = self.exc_str_args(msg)
    elif len(vals) > 1 and exc_base_of(name, "OSError"):
        oe = self.os_error(name, vals)
        return kept_args(self, Val(self.rt("pys_exc_new", "ptr", [f"ptr {oe[0]}", f"ptr {oe[1]}", f"ptr {oe[2]}"]), "exc"), name, vals)
    elif EXCEPTIONS.get(name, "") == "u":
        ue = self.unicode_error(name, vals)
        return kept_args(self, Val(self.rt("pys_exc_new", "ptr", [f"ptr {self.sconst(name)}", f"ptr {ue[0]}", f"ptr {ue[1]}"]), "exc"), name, vals)
    elif len(vals) > 1:
        msg = self.repr(self.tuple_(vals)).v
        args = self.rt("pys_str_slice", "ptr", [f"ptr {msg}", "i64 1", "i64 -1"])
    elif len(vals) == 1:
        msg = (self.repr(vals[0]) if name == "KeyError" else self.to_str(vals[0])).v
        if vals[0].t != "str" and name != "KeyError":
            args = self.repr(vals[0]).v  # (a KeyError's message is its argument's repr already)
        elif name != "KeyError":
            args = self.exc_str_args(msg)
    else:
        msg = self.sconst("")
    e = self.rt("pys_exc_new", "ptr", [f"ptr {self.sconst(name)}", f"ptr {msg}", f"ptr {args}"])
    if detail != "":
        e = self.rt("pys_exc_detail", "ptr", [f"ptr {e}", f"ptr {detail}"])
    return kept_args(self, Val(e, "exc"), name, vals)

def kept_args(self, e: Val, name: str, vals: list[Val]) -> Val:
    # exception e of builtin class name, made of arguments vals, keeping them as its args where the
    # program reads an exception's args (exc_argv)
    if EXCARGS[0] and not self.rtmode:
        a = self.exc_argv(name, vals)
        # (null: args that no object value holds, which raise NotImplementedError where read)
        self.rt("pys_exc_setargv", "void", [f"ptr {e.v}", f"ptr {a.v if a.v != '' else 'null'}"])
    return e

def gen_exc_argv(self, c: str, vals: list[Val]) -> Val:
    # the args of an exception of class c (a builtin's name or the program's) made of arguments
    # vals, where the program reads an exception's args (EXCARGS: from the attempt after the first
    # that compiled such a read, exc_args_of): a tuple of their object values, as CPython's
    # BaseException.__new__ and __init__ keep them, but for an OSError's filename, which leaves them
    # where it is not None (two to five arguments: Pystachy takes three). A value that cannot be an
    # object value is a compile error that names the remedy, as only such a program meets it.
    # Val("", "") for a UnicodeDecodeError, whose bytes no object value holds: its args raise
    # NotImplementedError (runtime.c's pys_exc_args, tests/deviations/exc_args_decode_error.py), as
    # for an argument of lib's own code that cannot be one
    if (self.derives(c, "UnicodeDecodeError") if c in self.classes else exc_base_of(c, "UnicodeDecodeError")):
        return Val("", "")
    if args_unknown_module(self, c) != "":
        return Val("", "")  # (its CPython __init__ assigns self.args: unknown, NotImplementedError where read)
    for v in vals:
        why = self.dyn_boxable(v.t)
        if why != "" and lib_file(self.line, self.libdir):
            return Val("", "")  # (lib's own exception: its args are unknown, not a remedy it cannot take)
        if why != "":
            fix = f"have {short(c)}.__init__ pass super().__init__() what can be one (str(x)) and keep x in a field" if c in self.classes else "pass str(x) or repr(x) of it, or keep it in a field of an exception class of the program"
            self.err(f"a program that reads an exception's args (e.args) keeps every exception's arguments as object values, and {why}: {fix}")
    osx = self.derives(c, "OSError") if c in self.classes else exc_base_of(c, "OSError")
    if osx and len(vals) == 3 and vals[2].t != "None":
        full = args_tuple(self, vals)
        if not is_opt(vals[2].t) and vals[2].t != "dyn":
            return args_tuple(self, vals[:2])
        cut = args_tuple(self, vals[:2])
        gone = self.dyn_test(vals[2], ["None"]) if vals[2].t == "dyn" else self.isnull(vals[2])
        return Val(self.select(gone, full, cut), "vtuple[dyn]")
    return args_tuple(self, vals)

def args_tuple(self, vals: list[Val]) -> Val:
    # a new tuple of the object values of vals (exc_argv)
    items = [self.dyn_id_box(v) for v in vals]
    raw = self.tuple_(items) if len(items) > 0 else Val("null", "None")
    return Val(self.rt("pys_vtuple_from", "ptr", [f"ptr {raw.v}", f"i64 {len(items)}"]), "vtuple[dyn]")

def gen_exc_args_read(self, o: Val) -> bool:
    # is o.args, of a value o, an exception's args (exc_args_of): of an exception, or an exception
    # object of the program whose class defines no attribute args of its own
    t = unopt(o.t)
    if t == "exc":
        return True
    return t in self.classes and self.classes[t].exc != "" and "args" not in self.classes[t].methods and "args" not in self.classes[t].ftypes

def gen_exc_args_of(self, o: Val, n: Node) -> Val:
    # e.args of exception (or exception object) o, node n: a tuple of object values (Any values in a
    # module that opts in to dynamic Any), CPython's: what the constructor took, then what
    # super().__init__(...) gives, and of an exception the run time raises, what CPython's has
    # (runtime.c's pys_exc_args). An attempt that gets here while the program keeps no args makes the
    # driver compile it again keeping them (NeedArgs), so that a program that never reads them keeps
    # its IR. A UnicodeDecodeError's args raise NotImplementedError where they are read (its bytes are
    # no object value); where the name can only be one (except UnicodeDecodeError as e), a compile
    # error with that remedy
    if self.rtmode:
        self.err("the attributes of an exception (e.args) are not supported in runtime mode")
    if not EXCARGS[0]:
        if self.drying:
            return Val("null", "vtuple[dyn]")  # (typed only: an attempt that compiles it restarts)
        raise NeedArgs()
    r = n.kids[0]
    if r.kind == "name" and decode_only(self, r.s):
        self.err(f"{r.s}.args of a UnicodeDecodeError is not supported: its args hold the bytes it could not decode, which no object value can hold; read str({r.s}) or repr({r.s}) instead")
    if is_opt(o.t):
        o = self.unwrap(o, "AttributeError: 'NoneType' object has no attribute 'args'")
    lost = args_unknown_module(self, o.t) if o.t in self.classes else ""
    if lost != "":
        self.err(f"{short(o.t)}.args is not supported: CPython's {lost} gives its exceptions other args than lib's port of it keeps; read str(e) or repr(e), or the exception's fields")
    if o.t == "exc":
        return Val(self.rt("pys_exc_args", "ptr", [f"ptr {o.v}"]), "vtuple[dyn]")
    self.notnone(o, "AttributeError: 'NoneType' object has no attribute 'args'")
    return Val(self.rt("pys_exc_oargs", "ptr", [f"ptr {o.v}"]), "vtuple[dyn]")

def gen_exc_stop_value(self, o: Val, n: Node) -> Val:
    # e.value of exception o (node n) outside the try statement that reads a coroutine's
    # (coroutines.stop_pattern): a StopIteration's first argument, None without one, as
    # StopIteration.__init__ sets it, an object value (runtime.c's pys_exc_stop_value), and of
    # an exception of another class, AttributeError. Its args are those the program keeps as it
    # reads an exception's args (exc_args_of: NeedArgs), with what a generator returned
    # (generators.stop_kept). Where a class derives from StopIteration, whose __init__ may set
    # value otherwise, a compile error
    if self.rtmode:
        self.err("the attributes of an exception (e.value) are not supported in runtime mode")
    subs = [c for c in self.classes.values() if c.exc != "" and exc_derives(c.exc, "StopIteration")]
    if len(subs) > 0:
        self.err(f"e.value of an exception is not supported where a class derives from StopIteration ({short(subs[0].name)}, whose __init__ may set it otherwise); catch it by its class")
    if not EXCARGS[0]:
        if self.drying:
            return Val("null", "dyn")  # (typed only: an attempt that compiles it restarts)
        raise NeedArgs()
    if is_opt(o.t):
        o = self.unwrap(o, "AttributeError: 'NoneType' object has no attribute 'value'")
    return Val(self.rt("pys_exc_stop_value", "ptr", [f"ptr {o.v}"]), "dyn")

def decode_only(self, me: str) -> bool:
    # does name me of the code being compiled hold only UnicodeDecodeErrors: bound by its except
    # clauses that name that class (alone, or in a tuple of it), and by nothing else of its scope
    node = self.curfn.node
    body = node.kids if node.kind == "block" else node.kids[2].kids if len(node.kids) > 2 else []
    other: dict[str, bool] = {}
    other_bindings(body, other)
    if me in other or (me in self.curfn.params):
        return False
    found = [0, 0]
    handlers_of(body, me, found)
    return found[0] > 0 and found[1] == 0

def handlers_of(body: list[Node], me: str, found: list[int]) -> None:
    # the except clauses of body (not of the functions and classes it defines) that bind name me:
    # found[0] counts those that name only UnicodeDecodeError, found[1] the others
    for st in body:
        if st.kind == "def" or st.kind == "class" or st.kind == "subclass":
            continue
        for k in st.kids:
            if k.kind == "except" and k.s == me:
                t = k.kids[0]
                cs = t.kids if t.kind == "tuple" else [t]
                only = len(cs) > 0 and all(x.kind == "name" and x.s == "UnicodeDecodeError" for x in cs)
                found[0 if only else 1] += 1
            if k.kind == "block":
                handlers_of(k.kids, me, found)
            elif k.kind == "except":
                handlers_of(k.kids[1].kids, me, found)

def gen_key_error(self, k: Val) -> None:
    # raise KeyError(k) of key k, which compiled code looked up: an exception that keeps k as its
    # args where the program reads them (EXCARGS) and k can be an object value, else raised by its
    # text, k's repr (of a bytes, whose args raise NotImplementedError: runtime.c's pys_exc_args)
    if EXCARGS[0] and self.eh and not self.rtmode and self.dyn_boxable(k.t) == "":
        self.throw(self.exc_value("KeyError", [k]))
        return
    self.raise_("KeyError", self.repr(k).v)

def gen_bytes_lookup(self, k: Val, kt: str, has: str, av: list[str], x: str) -> None:
    # before a dict's or set's operation that raises KeyError for key k of a table of key type kt
    # (av: its table and k's slot first; has: the table's membership test): where kt holds bytes,
    # which tables hold as they hold strs, so that the run time's KeyError would show a str (and,
    # where the program reads an exception's args, give one), a missing k raises the compiled
    # KeyError first (key_error: k's repr, b'...', and args unknown). Only where kt runs no user
    # code, a hash or an equality that the test would call a second time: bytes and tuples of
    # bytes and scalars (a tuple that holds an object is a descriptor that the run time leaves
    # unknown: key_args)
    if self.rtmode or "bytes" not in kt or not hashes_plainly(kt):
        return
    skip = ""
    if is_opt(k.t):
        # (None: what the operation does with it, after the test)
        skip = self.label()
        check = self.label()
        self.cbr(self.isnull(k), skip, check)
        self.place(check)
    miss = self.label()
    hit = self.label()
    found = self.rt(has, "i64", av[:2], x)
    self.cbr(self.num_cmp("==", Val(found, "int"), Val("0", "int")).v, miss, hit)
    self.place(miss)
    self.key_error(self.deref(k) if is_opt(k.t) else k)
    self.place(hit)
    if skip != "":
        self.br(skip)
        self.place(skip)

def hashes_plainly(t: str) -> bool:
    # does hashing and comparing a key of type t run no user code: a number, a str, a bytes, None,
    # and tuples of these (gen_bytes_lookup)
    u = unopt(t)
    if u in ["int", "float", "bool", "str", "bytes", "None", BIG]:
        return True
    if is_tuple(u):
        return all(hashes_plainly(x) for x in targs(u))
    return False

def args_unknown_module(self, c: str) -> str:
    # the module of lib's (EXCARGS_UNKNOWN) that defines exception class c or a base of it, whose
    # CPython __init__ assigns self.args, which its port does not: such an exception's args are
    # unknown (exc_argv), else ""
    for _ in range(len(self.classes) + 1):
        if c not in self.classes:
            return ""
        ci = self.classes[c]
        if ci.mod in EXCARGS_UNKNOWN and lib_file(ci.node.line, self.libdir):
            return ci.mod
        c = ci.base
    return ""

def gen_exit_(self, vals: list[Val], sysx: bool) -> None:
    # sys.exit(code) (sysx) and raise SystemExit(code): None is status 0, an int is the status,
    # and anything else is printed to stderr with status 1. In a program that has try or with, a code
    # whose str() or repr() the runtime would not show as CPython's (None, a bool, several
    # arguments, anything but an int or a str) is thrown as the exception exit_value makes; a
    # value that may be None (an object, or T | None) is tested first, and then is its T
    opt = len(vals) == 1 and (vals[0].t in self.classes or is_opt(vals[0].t))
    if self.eh and EXCARGS[0] and not self.rtmode:
        # (in a program that reads an exception's args, the exception that exit_value makes, which
        # keeps them: sys.exit(None) of a value that is None at run time is SystemExit(), as below)
        dyn = sysx and len(vals) == 1 and vals[0].t == "dyn"
        if sysx and len(vals) == 1 and is_vtuple(vals[0].t):
            self.err("sys.exit() of a tuple of run-time length is not supported in a program that reads an exception's args (its items would be them): give its items")
        if (sysx and opt) or dyn:
            # (an Any value that is None at run time, or a T | None: SystemExit())
            l1 = self.label()
            l2 = self.label()
            self.cbr(self.dyn_test(vals[0], ["None"]) if dyn else self.isnull(vals[0]), l1, l2)
            self.place(l1)
            self.throw(kept_args(self, self.no_code(), "SystemExit", []))
            self.place(l2)
            if is_opt(vals[0].t):
                vals = [self.deref(vals[0])]
        if dyn:
            # (an Any value that is a tuple at run time: its items are the args, as sys.exit(t)
            # calls SystemExit(*t))
            l3 = self.label()
            l4 = self.label()
            self.cbr(self.dyn_test(vals[0], ["vtuple[dyn]"]), l3, l4)
            self.place(l3)
            items = self.dyn_unbox(vals[0], "vtuple[dyn]", "sys.exit()")
            made = self.exit_value(vals)
            self.rt("pys_exc_setargv", "void", [f"ptr {made.v}", f"ptr {items.v}"])
            self.throw(made)
            self.place(l4)
        self.throw(kept_args(self, self.exit_value(vals), "SystemExit", vals))
        return
    if self.eh and not opt and (len(vals) != 1 or (vals[0].t != "int" and vals[0].t != "str")):
        self.throw(self.exit_value(vals))
        return
    if len(vals) > 1:
        self.rt("pys_exit_msg", "void", [f"ptr {self.repr(self.tuple_(vals)).v}"])
    elif len(vals) == 0 or vals[0].t == "None":
        self.rt("pys_exit", "void", ["i64 0"])
    elif vals[0].t == "int" or vals[0].t == "bool" or vals[0].t == BIG:
        self.rt("pys_exit", "void", [f"i64 {self.big_status(vals[0]).v}"])  # (a promoting int's: bigints.py)
    else:
        if vals[0].t in self.classes or is_opt(vals[0].t):
            # an object that is None at run time is status 0 too
            l1 = self.label()
            l2 = self.label()
            self.cbr(self.isnull(vals[0]), l1, l2)
            self.place(l1)
            if self.eh:
                # (sys.exit(None) is SystemExit(), but SystemExit(None) keeps its None, see exit_value)
                self.throw(self.no_code() if sysx else self.exit_value([Val("null", "None")]))
            else:
                self.rt("pys_exit", "void", ["i64 0"])
                self.unreachable()
            self.place(l2)
        if is_sopt(vals[0].t) or (self.eh and is_opt(vals[0].t)):
            self.exit_([self.deref(vals[0])], sysx)  # (an int is the status)
            return
        m = self.exit_member(vals[0])
        if m[0].v != "false":
            # an int-like enum's member is an int, and so the status
            l3 = self.label()
            l4 = self.label()
            if m[0].v != "true":
                self.cbr(m[0].v, l3, l4)
                self.place(l3)
            if self.eh:
                self.throw(Val(self.rt("pys_exc_exit", "ptr", [f"i64 {m[1].v}", f"ptr {self.to_str(vals[0]).v}", f"ptr {self.repr(vals[0]).v}"]), "exc"))
            else:
                self.rt("pys_exit", "void", [f"i64 {m[1].v}"])
                self.unreachable()
            if m[0].v == "true":
                return
            self.place(l4)
        if self.eh and vals[0].t != "str":
            self.throw(self.exc_value("SystemExit", vals))
            return
        self.rt("pys_exit_msg", "void", [f"ptr {self.to_str(vals[0]).v}"])
    self.unreachable()

def gen_exit_ints(self, t: str) -> list[str]:
    # the int-like enum classes whose member a value of static type t may be (exit_member)
    if t not in self.classes or self.classes[t].exc != "":
        return []
    return [k for k in self.refl_concrete(t) if self.enum_intlike(k)]

def gen_exit_member(self, v: Val) -> list[Val]:
    # sys.exit(v) and SystemExit(v) of a value v that is not None: [whether v is an int that is
    # an object here, that int]. CPython's int-like enum members are ints (IntEnum's and
    # IntFlag's, and those of an enum class of int and Enum), the status the program ends with;
    # here they are objects of their classes, which the object's class tells. Read the stored
    # int payload: __index__, __int__, and the mutable _value_ attribute cannot change it.
    ks = self.exit_ints(v.t)
    if len(ks) == 0:
        return [Val("false", "bool"), Val("0", "int")]
    if self.enum_intlike(v.t):
        return [Val("true", "bool"), self.mem_load(Val(self.fgep(v, self.classes[v.t].fpos[" enum int"]), "&int"))]
    end = self.label()
    isint = Ins("phi", "bool", "")
    status = Ins("phi", "int", "")
    tag = self.mload('int', v.v)
    for k in ks:
        hit = self.label()
        miss = self.label()
        self.cbr(self.num_cmp('==', Val(tag, "int"), Val(str(self.classes[k].tag), "int")).v, hit, miss)
        self.place(hit)
        member = Val(v.v, k)
        st = self.mem_load(Val(self.fgep(member, self.classes[k].fpos[" enum int"]), "&int"))
        self.incoming(isint, "true", self.cur)
        self.incoming(status, st.v, self.cur)
        self.br(end)
        self.place(miss)
    self.incoming(isint, "false", self.cur)
    self.incoming(status, "0", self.cur)
    self.br(end)
    self.place(end)
    return [Val(self.phi(isint), "bool"), Val(self.phi(status), "int")]

def gen_no_code(self) -> Val:
    # SystemExit(None): status 0, str(e) ""
    e = self.sconst("")
    return Val(self.rt("pys_exc_exit", "ptr", ["i64 0", f"ptr {e}", f"ptr {e}"]), "exc")

def gen_exit_value(self, vals: list[Val]) -> Val:
    # SystemExit(*vals): an int or bool code is the status the program ends with if nothing
    # catches it, None (or none) status 0; anything else is shown, with status 1. (sys.exit(None)
    # is SystemExit(), but SystemExit(None) shows its None: str(e) "None")
    if len(vals) == 0:
        return self.no_code()
    if len(vals) == 1 and (vals[0].t == "int" or vals[0].t == "bool" or vals[0].t == "None" or vals[0].t == BIG):
        s = self.to_str(vals[0]).v
        return Val(self.rt("pys_exc_exit", "ptr", [f"i64 {self.big_status(vals[0]).v if vals[0].t != 'None' else '0'}", f"ptr {s}", f"ptr {s}"]), "exc")
    if len(vals) == 1 and is_opt(vals[0].t):
        # a value that may be None: SystemExit(None), or the exception of the value it holds
        l1 = self.label()
        l2 = self.label()
        l3 = self.label()
        self.cbr(self.isnull(vals[0]), l1, l2)
        self.place(l1)
        e1 = self.exit_value([Val("null", "None")])
        b1 = self.cur
        self.br(l3)
        self.place(l2)
        e2 = self.exit_value([self.deref(vals[0])])
        b2 = self.cur
        self.br(l3)
        self.place(l3)
        ph = Ins("phi", "exc", "")
        self.incoming(ph, e1.v, b1)
        self.incoming(ph, e2.v, b2)
        return Val(self.phi(ph), "exc")
    if len(vals) == 1 and len(self.exit_ints(vals[0].t)) > 0:
        # an object that may be an int-like enum's member: an int, the status (exit_member)
        l1 = self.label()
        l2 = self.label()
        l3 = self.label()
        l4 = self.label()
        self.cbr(self.isnull(vals[0]), l2, l1)
        self.place(l1)
        m = self.exit_member(vals[0])
        self.cbr(m[0].v, l3, l2)
        self.place(l3)
        status = self.rt("pys_exc_exit", "ptr", [f"i64 {m[1].v}", f"ptr {self.to_str(vals[0]).v}", f"ptr {self.repr(vals[0]).v}"])
        b1 = self.cur
        self.br(l4)
        self.place(l2)
        shown = self.exc_value("SystemExit", vals)
        b2 = self.cur
        self.br(l4)
        self.place(l4)
        ph = Ins("phi", "exc", "")
        self.incoming(ph, status, b1)
        self.incoming(ph, shown.v, b2)
        return Val(self.phi(ph), "exc")
    return self.exc_value("SystemExit", vals)

def gen_exc_object(self, c: str, args: list[Node]) -> Val:
    # c(args), c an exception class: an object made as BaseException.__new__ makes it (its
    # ExcClass, and the args kept as str(e) and repr(e) show them, see exc_keep), with the
    # class-body defaults, then given to the __init__ of c or of the nearest base that has
    # one; without one, the class takes any positional arguments. All the arguments are
    # evaluated first, in order, as CPython evaluates them before it makes the object
    ci = self.classes[c]
    if ci.bad != "":
        self.err(ci.bad)
    line = self.line
    init = ci.methods["__init__"] if "__init__" in ci.methods else None
    vals: list[Val] = []
    kws: list[Node] = []
    if init is not None and len([a for a in args if a.kind == "kw" and not pure_arg(a.kids[0])]) > 0:
        # (a keyword argument that fits no parameter of __init__ is reported as call_fn reports
        # it, before the loop evaluates one with the type of its parameter)
        self.arity(init, 1, args)
    for a in args:
        if a.kind == "kw" and init is None:
            # (the keywords its builtin base's __init__ takes, ImportError's name and path, ...)
            self.exc_kw(ci.exc, [a], f"{short(c)}()")
            self.expr(a.kids[0], "")
        elif a.kind == "kw":
            # (its value is __init__'s, see vnode: E(xs, k=f(xs)) keeps xs as f left it, and a
            # k=f() that raises leaves no object made; a constant is evaluated where it goes)
            kws.append(a if pure_arg(a.kids[0]) else mk("kw", a.s, a.line, [self.vnode(self.expr(a.kids[0], self.kw_type(init, a.s)))]))
        else:
            j = len(vals) + 1
            vals.append(self.expr(a, init.ptypes[j] if init is not None and j < init.npos else ""))
    if init is not None and len(vals) >= init.npos:
        self.err(f"{short(init.cls)}.__init__() takes {init.npos} positional argument{'s' if init.npos > 1 else ''} but {len(vals) + 1} were given")
    o = self.alloc_fixed(c)
    self.nn[o.v] = True
    self.xcls[c] = True
    self.setfield(o, self.field(o, " cls"), " cls", Val(f"@x.{c}", "str"))
    # (with an __init__ of the program, an OSError's args are left empty, and a SystemExit's
    # code None, until its super().__init__() sets them, as OSError.__new__ and SystemExit.__init__ do;
    # an __init__ that surely keeps its own args before anything can read these needs none either)
    keep = vals if init is None or not self.derives(c, "OSError") else vals[:0]
    if init is not None and len(keep) > 0 and self.exc_init_keeps(c, init):
        keep = vals[:0]
    self.exc_keep(o, keep, init is None)
    self.class_defaults(o)
    self.line = line
    if init is not None:
        self.init_result(self.call_fn(init, [o] + vals, kws))
    return o

def exc_init_uses(n: Node, me: str, plain: dict[str, bool], nested: bool) -> bool:
    # whether code n, which runs before an exception class's __init__ calls BaseException's
    # (exc_init_keeps), can neither skip that call nor see what the constructor kept: it does not
    # return or yield (but in the functions it defines: nested), and it uses me, the object,
    # only as me.f of its plain fields f, read or assigned. Not me itself (passed on, str(me),
    # print(me), rebound), a method of it, a property, super() or locals(): each may read
    # str(me) or repr(me)
    k = n.kind
    if (k == "return" or k == "yield" or k == "await") and not nested:
        return False
    if k == "attr" and n.kids[0].kind == "name" and n.kids[0].s == me:
        return n.s in plain
    if k == "call" and n.kids[0].kind == "attr" and n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s == me:
        return False  # (me.m(...), or a function that a field holds, called)
    if k == "name" and n.s in ["locals", "vars", "eval", "exec", "dir", "breakpoint", "super"]:
        return False
    if k != "str" and k != "bytes" and (n.s == me or (k == "deco" and n.s.startswith(me + "."))):
        return False  # (me read, or bound: an except, import, walrus or def of the name)
    inner = nested or k == "def" or k == "lambda" or k == "class" or k == "subclass"
    for kid in n.kids:
        if not exc_init_uses(kid, me, plain, inner):
            return False
    return True


def gen_exc_init_keeps(self, c: str, init: FnInfo) -> bool:
    # whether the __init__ of exception class c, init (its own or a base's), surely calls
    # BaseException.__init__ (super().__init__(...) or Base.__init__(self, ...), which keep their
    # arguments again: super_call) before anything can read what the constructor keeps, so that
    # exc_object need not format c's arguments (CPython never does: str(e) and repr(e) format
    # e.args when they run). Only where that is certain: the call is a statement of the body
    # itself (not in an if, a loop, a try or a with), nothing before it returns, and until it
    # runs the object is used only for its plain fields (exc_init_uses). Where the call reaches
    # the __init__ of a base of the program instead, that __init__ must be such a one too
    ci = self.classes[c]
    if self.derives(c, "OSError") or self.derives(c, "SystemExit"):
        return False  # (their own fields: os_error, exit_value)
    for m in ["__new__", "__del__", "__getattr__", "__getattribute__", "__setattr__", "__delattr__"]:
        if m in ci.methods:
            return False
    f = init
    for _ in range(len(self.classes) + 1):
        if f.cls not in self.classes or f.node.kind != "def" or f.synthetic or f.prop or f.deco != "" or f.acc != "" or len(f.params) == 0:
            return False
        fc = self.classes[f.cls]
        if fc.exc == "" or fc.tag > 0 or not self.derives(c, f.cls):
            return False
        me = f.params[0]
        body = f.node.kids[2].kids
        loc: dict[str, bool] = {}
        local_names(body, loc)
        for p in f.params:
            loc[p] = True
        for nm in ["super", fc.base]:
            # (bound as gen_call finds it while it compiles f: a local of f, or of the program)
            if nm in self.funcs or nm in self.mvars or (nm == "super" and nm in self.classes):
                loc[nm] = True
        k = -1
        for i in range(len(body)):
            st = body[i]
            if has_kind(st, "yield") or has_kind(st, "await"):
                return False  # (a generator, whose body a call does not run)
            if k < 0 and st.kind == "expr" and st.kids[0].kind == "call" and st.kids[0].kids[0].kind == "attr" and st.kids[0].kids[0].s == "__init__":
                k = i
        if k < 0:
            return False
        # (the call as gen_call compiles it: super().__init__(...) where super is the builtin,
        # or Base.__init__(self, ...) of the class's base, without stars)
        call = body[k].kids[0]
        o = call.kids[0].kids[0]
        b = fc.base
        args: list[Node] = []
        if o.kind == "call" and len(o.kids) == 1 and o.kids[0].kind == "name" and o.kids[0].s == "super" and "super" not in loc:
            args = call.kids[1:]
        elif (o.kind == "name" and o.s == b and len(call.kids) > 1 and call.kids[1].kind == "name" and call.kids[1].s == me
              and b not in loc and len([a for a in call.kids if a.kind == "starred" or a.kind == "dstar"]) == 0):
            args = call.kids[2:]
        else:
            return False
        plain: dict[str, bool] = {}
        for x in fc.ftypes:
            dunder = x.startswith("__") and x.endswith("__")
            if not x.startswith(" ") and not dunder and len([ms for ms in [ci.methods, fc.methods] if x in ms or x + ".setter" in ms or x + ".deleter" in ms]) == 0:
                plain[x] = True
        for n in body[:k] + args:
            if not exc_init_uses(n, me, plain, False):
                return False
        if b in self.classes and "__init__" in self.classes[b].methods:
            f = self.classes[b].methods["__init__"]  # (super_call calls it with the object)
        else:
            return True  # (super_call keeps the arguments: exc_keep)
    return False


def gen_class_defaults(self, o: Val) -> None:
    # new object o's class-body defaults: CPython's class attributes, which o reads until it
    # assigns them, as it is made (exc_object, new_obj), so that a later call of its __init__
    # sees what o holds then. A class variable is read from the class (see getfield)
    ci = self.classes[o.t]
    for fl in ci.fields:
        if fl in ci.fdefault and o.t + "." + fl not in self.cvars:
            h = self.default_home(ci, fl)
            t = ci.ftypes[fl]
            identity = fl in ci.fbox and numeric_identity(t)
            if not is_const(ci.fdefault[fl]) or identity:
                self.class_default(h, fl)  # (compiled before the class statement runs)
            v = field_value(self, ci, fl, Val(self.mload(h.ftypes[fl], h.fglob[fl]), h.ftypes[fl])) if fl in h.fglob else field_value(self, ci, fl, self.expr(ci.fdefault[fl], t))
            if identity:
                self.dyn_id_read(v, self.class_slot(ci, fl, True).v)
            if is_callable(unopt(t)):
                v = self.instance_callback(o, fl, v)  # (an optional Callable's too)
            # (a class attribute bound to None that only its objects' stores type, class_none_type:
            # its None is stored as a field's that __init__ sets to None is, before that type is known)
            self.setfield(o, self.field(o, fl, t == NONEVAR), fl, v)

def gen_exc_keep(self, o: Val, vals: list[Val], coded: bool = True) -> None:
    # what exception object o keeps of its args vals (BaseException.__new__, and its __init__
    # through super().__init__): str(e) (a KeyError's: the repr of its one argument) and the
    # text between repr(e)'s parentheses; a SystemExit's status and whether its code is one
    # (unless coded is False: its code is None)
    c = o.t
    if len(vals) > 3 and self.derives(c, "OSError"):
        self.err(f"{short(c)}() with more than three arguments is not supported")
    if len(vals) > 1 and self.derives(c, "OSError"):
        oe = self.os_error(c, vals)  # ("[Errno n] text")
        sv = oe[1]
        av = oe[2]
    elif len(vals) == 0:
        sv = self.sconst("")
        av = sv
    elif len(vals) == 1:
        av = self.repr(vals[0]).v
        sv = av if self.derives(c, "KeyError") else self.to_str(vals[0]).v
    else:
        sv = self.repr(self.tuple_(vals)).v
        av = self.rt("pys_str_slice", "ptr", [f"ptr {sv}", "i64 1", "i64 -1"])
    self.setfield(o, self.field(o, " str"), " str", Val(sv, "str"))
    self.setfield(o, self.field(o, " args"), " args", Val(av, "str"))
    if EXCARGS[0] and not self.rtmode:
        # (e.args too, where the program reads an exception's args: its hidden field argv, which
        # runtime.c's pys_exc_oargs reads; null for a UnicodeDecodeError's, whose bytes it cannot
        # hold: reading them raises NotImplementedError)
        a = self.exc_argv(c, vals)
        self.setfield(o, self.field(o, " argv"), " argv", a if a.v != "" else Val("null", "vtuple[dyn]"))
    if self.derives(c, "SystemExit"):
        code = "0"
        hc = "true" if len(vals) == 0 or not coded else "false"
        t = vals[0].t if len(vals) == 1 and coded else ""
        if t == "int" or t == "bool" or t == BIG:
            code = self.big_status(vals[0]).v  # (a promoting int's: bigints.py)
        if t != "":
            # (an int | None or a bool | None is a status, 0 if it is None; another value that
            # may be None is one only if it is None)
            st = t == "int" or t == "bool" or t == BIG or t == "None" or (is_sopt(t) and (unopt(t) == "int" or unopt(t) == "bool" or t == BIGOPT))
            hc = "true" if st else self.isnull(vals[0]) if t in self.classes or is_opt(t) else "false"
        self.setfield(o, self.field(o, " code"), " code", Val(code, "int"))
        self.setfield(o, self.field(o, " hc"), " hc", Val(hc, "bool"))
        if is_sopt(t) and (unopt(t) == "int" or unopt(t) == "bool" or t == BIGOPT):
            l1 = self.label()
            l2 = self.label()
            self.cbr(self.isnull(vals[0]), l2, l1)
            self.place(l1)
            self.setfield(o, self.field(o, " code"), " code", self.big_status(self.deref(vals[0])))
            self.place(l2)
        if len(self.exit_ints(t)) > 0:
            # (an int-like enum's member is an int, and so a status: exit_member)
            l1 = self.label()
            l2 = self.label()
            self.cbr(self.isnull(vals[0]), l2, l1)
            self.place(l1)
            m = self.exit_member(vals[0])
            self.setfield(o, self.field(o, " code"), " code", m[1])
            self.setfield(o, self.field(o, " hc"), " hc", m[0])
            self.place(l2)

def gen_exc_of(self, v: Val, caught: bool = False) -> Val:
    # the exception that raises exception object v; caught: by a raise statement that a try of its
    # function catches (Loader's multi_raises)
    if len(MULTIRUN) > 0 and not caught:
        # (an object of a class of a function that may run more than once, as an exception that may
        # leave its run, which no type would tell holds it: only such a raise raises one)
        self.multirun_keep(v.t, "exc")
    self.notnone(v, "TypeError: exceptions must derive from BaseException")
    return Val(self.rt("pys_exc_user", "ptr", [f"ptr {v.v}"]), "exc")

def gen_exc_brepr(self, o: Val) -> Val:
    # BaseException.__repr__ of exception object o: the name of its class, and its args
    a = self.getfield(o, self.field(o, " args"), " args")
    return Val(self.rt("pys_exc_brepr", "ptr", [f"ptr {o.v}", f"ptr {a.v}"]), "str")

def gen_super_own_init(self, args: list[Node]) -> Val:
    # Initialize a temporary unbound super object, whose value cannot escape this call.
    # Argument effects precede every arity/type check; successful initialization returns
    # None and does not change the method's original receiver.
    vals: list[Val] = []
    keywords = False
    for arg in args:
        keywords = keywords or arg.kind == "kw"
        vals.append(self.expr(arg.kids[0] if arg.kind == "kw" else arg, ""))
    if self.term:
        return Val("null", "None")
    if keywords or len(vals) > 2:
        self.raise_("TypeError", self.sconst("super() takes no keyword arguments" if keywords else f"super() takes at most 2 arguments ({len(vals)} given)"))
        return Val("null", "None")
    if len(vals) == 0:
        return Val("null", "None")
    line = self.line
    first = vals[0]
    named = self.exc_class(args[0]) if args[0].kind == "name" else ""
    if first.t.startswith("fn[b:") and first.t[5:-1] in "bool bytearray bytes classmethod complex dict enumerate filter float frozenset int list map memoryview object property range reversed set slice staticmethod str super tuple type zip".split():
        named = first.t[5:-1]
    exception_type = unopt(first.t) == "exctype"
    unsupported = ""
    if not exception_type and named == "":
        valid = ""
        if first.t == "dyn":
            valid = self.label()
            invalid = self.label()
            self.cbr(self.dyn_test(first, ["%class:type"]), valid, invalid)
            self.place(invalid)
        actual_name = self.refl_type_attr(self.vnode(first), "__name__")
        absent = self.dyn_test(first, ["None"]) if first.t == "dyn" else self.isnull(first)
        actual_name = Val(self.select(absent, Val(self.sconst("None"), "str"), actual_name), "str")
        message = mk("binop", "+", line, [mk("str", "super() argument 1 must be type, not ", line, []), self.vnode(actual_name)])
        self.raise_("TypeError", self.expr(message, "str").v)
        if valid == "":
            return Val("null", "None")
        self.place(valid)
        unsupported = "a runtime-selected non-exception class"
    if exception_type:
        self.notnone(first, "TypeError: super() argument 1 must be type, not None")
    if len(vals) == 1 or vals[1].t == "None":
        return Val("null", "None")
    second = vals[1]
    other = self.exc_class(args[1]) if args[1].kind == "name" else ""
    if second.t.startswith("fn[b:") and second.t[5:-1] in "bool bytearray bytes classmethod complex dict enumerate filter float frozenset int list map memoryview object property range reversed set slice staticmethod str super tuple type zip".split():
        other = second.t[5:-1]
    if named != "" and second.t in self.classes and self.derives(second.t, named):
        return Val("null", "None")  # actual subclasses and None both satisfy supercheck
    if second.t == "dyn" and other == "":
        unsupported = "a dynamic receiver"
    if named != "" and not exception_type and other == "" and unopt(second.t) != "exctype" and self.isinst("None", mk("name", named, line, [])) < 0:
        unsupported = "an unsupported builtin instance check for " + named
    if second.t in self.classes and any(self.derives(c.name, second.t) and ("__class__" in c.ftypes or "__class__" in c.methods) for c in self.classes.values()):
        unsupported = "a receiver overriding __class__"
    if unsupported != "":
        # Reject only this executed null arm. The same method with a non-null original
        # receiver still calls its base initializer, including previously accepted code.
        done = self.label()
        bad = self.label()
        absent = self.dyn_test(second, ["None"]) if second.t == "dyn" else self.isnull(second)
        self.cbr(absent, done, bad)
        self.place(bad)
        self.raise_("NotImplementedError", self.sconst("initializing an unbound super object with " + unsupported + " is not supported"))
        self.place(done)
        return Val("null", "None")
    class_receiver = unopt(second.t) == "exctype" or other != ""
    target = self.vnode(first) if exception_type else mk("name", named, line, [])
    if class_receiver and not exception_type:
        compatible = named == "object" or named == "type" or (other != "" and (other == named or (other == "bool" and named == "int") or self.derives(other, named)))
        check = mk("True" if compatible else "False", "", line, [])
    elif class_receiver and unopt(second.t) != "exctype":
        check = mk("False", "", line, [])
    else:
        check = mk("call", "", line, [mk("name", "issubclass" if class_receiver else "isinstance", line, []), self.vnode(second), target])
    # None is valid even for a statically optional second argument; short-circuit before
    # issubclass or diagnostics inspect an optional class object's name.
    check = mk("boolop", "or", line, [mk("cmp", "is", line, [self.vnode(second), mk("None", "", line, [])]), check])
    good = self.expr(check, "bool")
    done = self.label()
    bad = self.label()
    self.cbr(good.v, done, bad)
    self.place(bad)
    actual = mk("attr", "__name__", line, [self.vnode(second)]) if class_receiver else self.vnode(self.refl_type_attr(self.vnode(second), "__name__"))
    expected = mk("attr", "__name__", line, [self.vnode(first)]) if exception_type else mk("str", own_name(named), line, [])
    message = mk("str", "super(type, obj): obj (" + ("type " if class_receiver else "instance of "), line, [])
    for part in [actual, mk("str", ") is not an instance or subtype of type (", line, []), expected, mk("str", ").", line, [])]:
        message = mk("binop", "+", line, [message, part])
    self.raise_("TypeError", self.expr(message, "str").v)
    self.place(done)
    return Val("null", "None")

def gen_super_call(self, sc: Node, m: str, args: list[Node], based: bool = False, read: bool = False, own_bound: bool = False, captured: Val | None = None) -> Val:
    # super().m(args) in a method of an exception class (based: Base.m(self, args), for its
    # base): the base's method m, or what BaseException's __init__ (keep the args), __str__ and
    # __repr__ do
    cls = self.curfn.cls
    # the object super() binds: the method's first parameter, self (a static method's first
    # argument); none in a class method, whose super() binds cls, the class
    me0 = self.curfn.params[0] if cls != "" and len(self.curfn.params) > 0 and (based or len(sc.kids) > 1 or self.curfn.deco != "classmethod") else ""
    # (super(C, self), in a method of class C, is super(): C as the loader qualifies it, m$C in
    # module m, and read as the module's name, not a local's)
    same = len(sc.kids) == 3 and sc.kids[1].kind == "name" and sc.kids[1].s == cls and self.globread(cls) and sc.kids[2].kind == "name" and sc.kids[2].s == me0
    if cls != "" and self.bkind(cls) != "":
        # super().m(args) in a method of a class deriving from a builtin container: the
        # container's own m, on the object as that container (builtin_bases.py)
        if (len(sc.kids) > 1 and not same) or me0 == "" or read:
            self.err(f"super() in a class that derives from {self.bkind(cls)} is only supported as super().method(...) in an instance method (super({short(cls)}, self) is super())")
        return self.bsuper(self.expr(mk("name", me0, sc.line, []), "") if captured is None else captured, m, args)
    ordinary = cls in self.classes and self.classes[cls].tag > 0
    if ordinary and len(sc.kids) == 3 and sc.kids[1].kind == "name" and sc.kids[1].s in self.classes and self.derives(cls, sc.kids[1].s) and self.globread(sc.kids[1].s) and sc.kids[2].kind == "name" and sc.kids[2].s == me0:
        same = True
    if (len(sc.kids) > 1 and not same) or cls == "" or (self.classes[cls].exc == "" and not ordinary):
        self.err("super() is only supported without arguments in a method of a class with a supported base (super(C, self) in a method of C is super())")
    if me0 == "":
        self.err("super() in a class method (which binds cls, the class) or a static method without parameters is not supported")
    me = self.expr(mk("name", me0, sc.line, []), "") if captured is None else captured
    start = sc.kids[1].s if ordinary and len(sc.kids) == 3 else cls
    if m == "__init__" and not based and any(a.kind == "starred" or a.kind == "dstar" for a in args):
        # Retain the receiver that super() read before the generic star binder evaluates
        # argument effects, which can reassign the method's first local parameter.
        callee = mk("supercallee", m, sc.line, [sc, self.vnode(me)])
        return self.star_call(mk("call", "", sc.line, [callee] + args), "")
    if not own_bound and not based and not read and (m == "__init__" or (m in ["__str__", "__repr__"] and len(args) == 0)) and me.v not in self.nn:
        # An unbound super object retains its own initializer and string wrappers.
        # For a bound receiver, keep the normal base method and its side effects.
        receiver = self.vnode(me)
        condition = mk("cmp", "is", sc.line, [receiver, mk("None", "", sc.line, [])])
        own = mk("superowninit", "", sc.line, args) if m == "__init__" else mk("str", f"<super: <class '{short(start)}'>, NULL>", sc.line, [])
        call = mk("superbound", m, sc.line, [sc, receiver] + args)
        return self.expr(mk("ifexp", "", sc.line, [condition, own, call]), "")
    if not based:
        # super(C, None) is unbound: its attribute lookup fails before call arguments.
        # Explicit C.m(None, ...) can reach here through a nullable specialization.
        self.notnone(me, f"AttributeError: 'super' object has no attribute '{m}'")
    b = self.classes[start].base
    if b in self.classes and m in self.classes[b].methods:
        bm = self.classes[b].methods[m]
        if bm.prop:
            if based:
                self.err(f"{short(b)}.{m} is a property: read it on an instance")
            value = self.call_fn(bm, [me], [], direct=True)
            return value if read else self.obj_call(value, args, "")
        if read:
            self.err("reading super() attributes is only supported for properties")
        if bm.deco != "" and not based:
            # a static or class method of the base gets no object (Base.m(self, ...) passes
            # self as its first argument), and a class method's cls would be the object's class
            self.cls_bound(bm, cls, True)
            return self.call_fn(bm, [], args, direct=True)
        # Explicit Base.m(self, ...) may forward None from an unbound class call.
        # Preserve that nullable specialization; only actual super() lookup checked me.
        return self.call_fn(bm, [me], args, direct=True, unbound=based)
    if read:
        self.err(f"super() has no supported property '{m}' in the base of {short(cls)}")
    if ordinary:
        if m == "__init__" and b == "":
            if len(args) != 0:
                self.err("object.__init__() takes exactly one argument (the instance to initialize)")
            return Val("null", "None")
        self.err(f"super() has no supported method '{m}' in the base of {short(cls)}")
    if m == "__init__":
        self.exc_kw(b, args, f"{short(b)}.__init__()")
        vals = self.exc_vals(args)
        if based:
            # Builtin descriptors reject None after evaluating the explicit arguments.
            # A user base without its own initializer inherits this builtin's wrapper.
            descriptor = self.classes[b].exc if b in self.classes else b
            self.notnone(me, f"TypeError: descriptor '__init__' requires a '{descriptor}' object but received a 'NoneType'")
        self.exc_keep(me, vals)
        return Val("null", "None")
    if (m == "__str__" or m == "__repr__") and len(args) == 0:
        if based:
            # CPython 3.13's supported exception bases with their own __str__ wrapper;
            # the other string wrappers, and every supported __repr__, are BaseException's.
            descriptor = "BaseException"
            if m == "__str__":
                for candidate in ["AttributeError", "ImportError", "KeyError", "NameError", "OSError"]:
                    if self.derives(b, candidate):
                        descriptor = candidate
            self.notnone(me, f"TypeError: descriptor '{m}' requires a '{descriptor}' object but received a 'NoneType'")
        return self.getfield(me, self.field(me, " str"), " str") if m == "__str__" else self.exc_brepr(me)
    self.err(f"super().{m}() is not supported: only __init__, __str__, __repr__ and the methods of a base class of the program")
    return me

def gen_exc_helpers(self, c: str) -> None:
    # the ExcClass of exception class c (runtime.c's exceptions): its name, which an except
    # clause matches, the name an uncaught exception's line shows, and its str, repr and (for
    # a SystemExit) exit functions: those of the class, or BaseException's
    ci = self.classes[c]
    line = ci.node.line
    me = mk("name", "self", line, [])
    noann = mk("noann", "", line, [])
    bodies: list[list[Node]] = []
    for m in ["__str__", "__repr__"]:
        if m in ci.methods:
            r = mk("call", "", line, [mk("attr", m, line, [me])])
        elif m == "__str__":
            r = mk("attr", " str", line, [me])
        else:
            r = mk("call", "", line, [mk("name", "__pys_exc_repr", line, []), me])
        bodies.append([mk("return", "", line, [r])])
    if self.derives(c, "SystemExit"):
        # the SystemExit that ends the program as this one does (exit_value)
        sysexit = mk("name", "SystemExit", line, [])
        code = mk("block", "", line, [mk("return", "", line, [mk("call", "", line, [sysexit, mk("attr", " code", line, [me])])])])
        bodies.append([mk("if", "", line, [mk("attr", " hc", line, [me]), code, mk("block", "", line, [])]),
                       mk("return", "", line, [mk("call", "", line, [sysexit, mk("attr", " str", line, [me])])])])
    names = ["str", "repr", "exit"]
    for i in range(len(bodies)):
        f = FnInfo(names[i], f"@x.{names[i]}.{c}", ci.node, c)
        f.params = ["self"]
        f.ptypes = [c]
        f.defaults = [noann]
        f.dglob = [""]
        f.ret = "exc" if i == 2 else "str"
        self.function(f, bodies[i])
    d = Data("exception", f"@x.{c}")
    d.refs = [self.sconst(c), self.sconst(self.exc_disp(c)), f"@x.str.{c}", f"@x.repr.{c}", f"@x.exit.{c}" if len(bodies) == 3 else "null"]
    d.text = "global" if c in self.xmods else ""  # (C.__module__ = v writes its displayed name: exc_set_module)
    self.consts.append(d)

def gen_exc_disp(self, c: str) -> str:
    # the name of exception class c that its uncaught exceptions show, and its __module__: its
    # module's and its own ("mods.errs.Missing", "Missing" in the main program), or those of a
    # __module__ = "name" in its own class body, which CPython's class takes from its namespace
    ci = self.classes[c]
    if "__module__" not in ci.fdefault or "__module__" not in self.body_names(ci.node) or ci.fdefault["__module__"].kind != "str":
        return shown(c)
    m = ci.fdefault["__module__"].s
    if m == "builtins":
        self.err(f"__module__ = 'builtins' in the body of class {short(c)} is not supported")
    return short(c) if m == "__main__" else m + "." + short(c)

def gen_exc_set_module(self, cn: Node, v: Val) -> None:
    # C.__module__ = v of exception class C of the program: its ExcClass's displayed name becomes
    # v's and C's (runtime.c's pys_exc_setmodule), which an uncaught exception's line, C.__module__
    # and type(e).__module__ show from then on, as CPython's traceback shows the class's __module__;
    # so does the class variable of a __module__ in its body, which its objects read
    c = cn.s
    self.class_ready(cn)
    if v.t != "str":
        self.err(f"assigning {typestr(v.t)} to {short(c)}.__module__ is not supported: assign a str")
    self.xcls[c] = True
    self.rt("pys_exc_setmodule", "void", [f"ptr @x.{c}", f"ptr {v.v}"])
    if c + ".__module__" in self.cvars:
        self.class_store(self.cvar(cn, "__module__"), "__module__", v)

def gen_throw(self, e: Val) -> None:
    # raise exception e: to the landing block around, or out of the function (pys_throw)
    i = Ins("throw", "", "")
    i.a = [e]
    self.runtime("pys_throw")
    self.add(i)
    self.term = True

def gen_raise_(self, name: str, msg: str, kind: str = "") -> None:
    # raise exception name: the error line is "<kind>: <msg>", where kind is name unless given. A
    # NotImplementedError the compiler raises stands for an operation it could not compile, which
    # check --stubs lists (diagnostics.STUBS): a raise statement's goes to gen_raise_op directly
    if LISTSTUBS[0] and name == "NotImplementedError":
        STUBS[stub_key(self.line, self.strvals[int(msg[3:])] if msg.startswith("@s.") else "")] = True
    gen_raise_op(self, name, msg, kind)

def gen_raise_op(self, name: str, msg: str, kind: str = "") -> None:
    i = Ins("raise", "", name)
    i.a = [Val(kind if kind != "" else self.sconst(name), "str"), Val(msg, "str")]
    self.runtime("pys_raise")
    self.add(i)
    self.term = True

def gen_exc_class_value(self, c: str) -> Val:
    # exception class c as a value: its class object (runtime.c's exceptions), a builtin class's
    # (OSError's other names are OSError) or one of the program's, whose ExcClass it holds and
    # whose objects a call of a class object makes (exc_call: the program's classes used as
    # values, xvals)
    if c in self.classes:
        if self.classes[c].hook != "":
            self.err(self.classes[c].hook)
        self.xcls[c] = True
        self.xvals[c] = True
        r = self.rt("pys_exc_proto", "ptr", [f"ptr {self.sconst(c)}", f"ptr @x.{c}"])
    else:
        k = "OSError" if c == "IOError" or c == "EnvironmentError" else c
        r = self.rt("pys_exc_proto", "ptr", [f"ptr {self.sconst(k)}", "ptr null"])
    self.nn[r] = True
    return Val(r, "exctype")

def gen_exc_type_of(self, v: Val) -> Val:
    # type(v) of an exception, or of an object of an exception class of the program, which may be
    # None (an exception too, opt[exc]): NoneType then, a class object of that name too (no
    # exception class's). A call of the class object may make an object of v's class (exc_ctors:
    # the classes deriving from v's)
    self.xtypes[unopt(v.t)] = True
    if v.t == "exc" or v.v in self.nn:
        r = self.rt("pys_exc_canon", "ptr", [f"ptr {v.v if v.t == 'exc' or v.t == 'opt[exc]' else self.exc_of(v).v}"])
        self.nn[r] = True
        return Val(r, "exctype")
    e0 = self.cur
    l1 = self.label()
    l2 = self.label()
    nt = self.exc_none_class().v
    self.cbr(self.ptr_cmp('==', v, Val('null', 'None')).v, l2, l1)
    self.place(l1)
    r = self.rt("pys_exc_canon", "ptr", [f"ptr {v.v if v.t == 'opt[exc]' else self.rt('pys_exc_user', 'ptr', [f'ptr {v.v}'])}"])
    e1 = self.cur
    self.br(l2)
    self.place(l2)
    ph = Ins("phi", "exctype", "")
    self.incoming(ph, nt, e0)
    self.incoming(ph, r, e1)
    r = self.phi(ph)
    self.nn[r] = True
    return Val(r, "exctype")

def gen_exc_tree(self) -> str:
    # the exception classes, builtin and of the program, each with those it is or derives from,
    # itself first ("\2K\1K\1A\1B\1..."): what tells runtime.c's pys_exc_sub whether a class
    # derives from one that a value gives
    if self.exctree == "":
        out: list[str] = []
        for k in EXCBASES:
            out.append("\x02" + k + "\x01" + "\x01".join([b for b in EXCBASES if exc_derives(k, b)]) + "\x01")
        xs = [c for c in self.classes if self.classes[c].exc != ""]
        for c in xs:
            bs = [c] + [x for x in xs if x != c and self.derives(c, x)] + [b for b in EXCBASES if self.derives(c, b)]
            out.append("\x02" + c + "\x01" + "\x01".join(bs) + "\x01")
        self.exctree = self.sconst("".join(out))
    return self.exctree

def gen_exc_sub(self, a: Val, b: Val) -> Val:
    # is a's class (an exception's, or class object a's) class object b's, or derived from it
    r = self.rt("pys_exc_sub", "i64", [f"ptr {a.v}", f"ptr {b.v}", f"ptr {self.exc_tree()}"])
    return self.num_cmp('!=', Val(r, "int"), Val('0', "int"))

def gen_exc_dynamic(self, t: Node) -> bool:
    # is t, isinstance's or issubclass's second argument, a value that holds exception classes
    # (exc_held), or a tuple display of such values and classes named, rather than names alone
    # (exc_classes)
    if t.kind == "tuple":
        held = [x for x in t.kids if x.kind != "starred" and self.exc_held(x)]
        return len(held) > 0 and len(held) + len([x for x in t.kids if self.exc_classes(x)]) == len(t.kids)
    return self.exc_held(t)

def gen_exc_held(self, t: Node) -> bool:
    # does t, a variable or a field of an object a variable holds, hold exception classes (a class
    # object, which may be None, or a tuple of them), as their types say without compiling t; or
    # another expression that is no type, as dry() types it: type(x) of an exception x, which x's
    # type tells (so that type("") keeps isinstance()'s error), a conditional expression whose
    # values hold them or name them, kinds[0], pick(), a.b.c
    v = ""
    x: Node | None = None
    if t.kind == "call":
        x = self.refl_typeof(t)
    if t.kind == "name":
        v = self.static_type(t)
    elif t.kind == "val":
        v = self.vnodes[int(t.s)].t
    elif t.kind == "attr" and t.kids[0].kind == "name" and self.dotted(t) == "":
        o = unopt(self.static_type(t.kids[0]))
        v = self.classes[o].ftypes.get(t.s, "") if o in self.classes and t.s not in self.classes[o].methods else ""
    elif x is not None:
        u = unopt(self.dry(x))
        return u == "exc" or (u in self.classes and self.classes[u].exc != "")
    elif t.kind == "ifexp":
        for k in t.kids[1:]:
            if not (k.kind == "name" and self.exc_classes(k)) and not self.exc_held(k):
                return False
        return True
    elif (t.kind == "call" or t.kind == "index" or (t.kind == "attr" and t.s != "__class__")) and self.dotted(t) == "" and not self.puretype(t, False):
        v = self.dry(t)
    return self.exc_holds(v)

def gen_exc_holds(self, t: str) -> bool:
    # is t a class object's type (which may be None), or a tuple's of such items
    u = unopt(t)
    if is_tuple(u):
        return len(targs(u)) > 0 and len([x for x in targs(u) if not self.exc_holds(x)]) == 0
    return u == "exctype"

def gen_exc_test(self, v: Val, t: Node, what: str) -> Val:
    # issubclass(v, t) (what: "issubclass") of a class object v, or isinstance(v, t), t a value
    # (exc_dynamic): a class object, or a tuple of them, of which v's class is one or derives
    # from one, v being an exception (or an object of an exception class of the program). None is
    # an instance of NoneType's class object only (exc_none_class), and a value of another type
    # (a class object, a str) of none. t is evaluated first, as CPython builds its arguments
    # before it tests them, then its classes in turn (exc_any)
    bs = [self.expr(x, "") for x in t.kids] if t.kind == "tuple" else [self.expr(t, "")]
    for b in bs:
        self.exc_flat(b.t, what)
    if what == "issubclass":
        return self.exc_any(v, bs, what)
    u = unopt(v.t)
    xc = u == "exc" or (u in self.classes and self.classes[u].exc != "")
    nul = self.isnull(v)
    if nul == "true":
        return self.exc_any(Val("null", "None"), bs, what)
    if nul == "false":
        return self.exc_any((v if v.t == "exc" else Val(self.rt("pys_exc_user", "ptr", [f"ptr {v.v}"]), "exc")) if xc else Val("null", ""), bs, what)
    l1 = self.label()
    l2 = self.label()
    l3 = self.label()
    self.cbr(nul, l2, l1)
    self.place(l1)
    r = self.exc_any((Val(v.v, "exc") if u == "exc" else Val(self.rt("pys_exc_user", "ptr", [f"ptr {v.v}"]), "exc")) if xc else Val("null", ""), bs, what)
    e1 = self.cur
    self.br(l3)
    self.place(l2)
    rn = self.exc_any(Val("null", "None"), bs, what)
    e2 = self.cur
    self.br(l3)
    self.place(l3)
    ph = Ins("phi", "bool", "")
    self.incoming(ph, r.v, e1)
    self.incoming(ph, rn.v, e2)
    return Val(self.phi(ph), "bool")

def gen_exc_flat(self, t: str, what: str) -> None:
    # are the classes that a value of type t gives isinstance() or issubclass() (what) class
    # objects (or None, which raises TypeError where it is tested): a class object's type, or a
    # tuple's of such items, tuples among them too
    u = unopt(t)
    if is_tuple(u):
        for x in targs(u):
            self.exc_flat(x, what)
    elif u != "exctype" and what == "isinstance":
        self.err("isinstance() is only supported with the builtin types and classes as its second argument")
    elif u != "exctype":
        self.err(f"issubclass() of a class object takes exception classes, or tuples of them, not {typestr(t)}")

def gen_exc_any(self, v: Val, bs: list[Val], what: str) -> Val:
    # does v's class derive from one of the classes bs give isinstance() or issubclass() (what):
    # class objects and tuples of them, tested in turn as CPython tests a tuple's items, where the
    # first that it does stops and None raises TypeError where it is reached. v None is an
    # instance of NoneType's class object only; v of type "", a value of another type, of none:
    # only the raise then
    if v.t == "":
        self.exc_each(v, bs, what, "", Ins("phi", "bool", ""))
        return Val("false", "bool")
    done = self.label()
    ph = Ins("phi", "bool", "")
    self.exc_each(v, bs, what, done, ph)
    self.incoming(ph, "false", self.cur)
    self.br(done)
    self.place(done)
    return Val(self.phi(ph), "bool")

def gen_exc_each(self, v: Val, bs: list[Val], what: str, done: str, ph: Ins) -> Val:
    # exc_any's tests of v against bs in turn, a match branching to done (true, to phi ph); what
    # it returns is v as issubclass() has checked it (arg 1), before the first class it tests
    for b in bs:
        if what == "issubclass" and (is_opt(b.t) or not is_tuple(b.t)):
            v = self.unwrap(v, "TypeError: issubclass() arg 1 must be a class")
        if what == "isinstance":
            b = self.unwrap(b, "TypeError: isinstance() arg 2 must be a type, a tuple of types, or a union")
        else:
            b = self.unwrap(b, "TypeError: issubclass() arg 2 must be a class, a tuple of classes, or a union")
        if is_tuple(b.t):
            v = self.exc_each(v, [self.tget(b, i) for i in range(len(targs(b.t)))], what, done, ph)
        elif v.t != "":
            nxt = self.label()
            self.incoming(ph, "true", self.cur)
            self.cbr((self.ptr_cmp('==', b, self.exc_none_class()) if v.t == "None" else self.exc_sub(v, b)).v, done, nxt)
            self.place(nxt)
    return v

def gen_exc_none_class(self) -> Val:
    # NoneType's class object, which type() gives of an exception that is None: None is its
    # instance, and it derives from no exception class
    r = self.rt("pys_exc_proto", "ptr", [f"ptr {self.sconst('NoneType')}", "ptr null"])
    self.nn[r] = True
    return Val(r, "exctype")

def gen_exc_call(self, c: Val, args: list[Node], how: int = 0) -> Val:
    # c(args) of class object c (an exception class's: exctype), the class evaluated first, then
    # the arguments (one positional argument at most): an object of its class. The function that
    # makes one of a class of the program from the arguments of this call's types is in the table
    # of those types (exc_ctors), which runtime.c's pys_exc_ctor looks c's class up in; a
    # builtin class's object is pys_exc_make's (exc_make). how is 8 for raise c and 16 for raise ...
    # from c: what NoneType's class object (type() of an exception that is None) raises there
    for a in args:
        if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar":
            self.err("a call of an exception class held as a value is supported with positional arguments only")
    if len(args) > 1:
        self.err("a call of an exception class held as a value is supported with one argument at most")
    vals = [self.expr(a, "") for a in args]
    c = self.unwrap(c, "TypeError: 'NoneType' object is not callable")
    sig = vals[0].t if len(vals) > 0 else ""
    if sig not in self.xsigs:
        self.xsigs[sig] = len(self.xsigs)
    fp = self.rt("pys_exc_ctor", "ptr", [f"ptr {c.v}", f"ptr @x.mk.{self.xsigs[sig]}"])
    l1 = self.label()
    l2 = self.label()
    l3 = self.label()
    self.cbr(self.scalar_cmp('eq', Val(fp, '%ptr'), Val('null', '%ptr')), l2, l1)
    self.place(l1)
    i = Ins("icall", "exc", "")
    i.a = [Val(fp, "%ptr")] + [v for v in vals if v.t != "None"]  # (its code; an argument that is None is not passed)
    if dynamic_program():
        i.a.extend([self.dyn_id_box(v) for v in vals if numeric_identity(v.t)])
    self.put(i, 1)
    e1 = self.cur
    self.br(l3)
    self.place(l2)
    r2 = self.exc_make(c, vals, how)
    e2 = self.cur
    self.br(l3)
    self.place(l3)
    ph = Ins("phi", "exc", "")
    self.incoming(ph, tmpname(i.r[0]), e1)
    self.incoming(ph, r2.v, e2)
    r = self.phi(ph)
    self.nn[r] = True
    return Val(r, "exc")

def gen_exc_make(self, c: Val, vals: list[Val], how: int = 0) -> Val:
    # an object of the builtin class of class object c, of the arguments vals (none or one):
    # runtime.c's pys_exc_make, given the argument's str() and repr(), whether it is true (a
    # SyntaxError's traceback line) and its status where it is an int, a bool or None (a
    # SystemExit's code)
    if len(vals) == 0:
        e = self.sconst("")
        return kept_args(self, Val(self.rt("pys_exc_make", "ptr", [f"ptr {c.v}", "i64 0", f"ptr {e}", f"ptr {e}", f"i64 {how}", "i64 0"]), "exc"), "Exception", vals)
    v = vals[0]
    s = self.to_str(v).v
    r = self.repr(v).v
    u = unopt(v.t)
    if u in self.classes or is_union(u):
        # (an object whose truth may call its __bool__ or __len__, which CPython calls for no
        # class: tested only where c is of SyntaxError's family, whose traceback line shows it)
        e0 = self.cur
        l1 = self.label()
        l2 = self.label()
        self.cbr(self.exc_sub(c, self.exc_class_value("SyntaxError")).v, l1, l2)
        self.place(l1)
        tv = self.truth(v)
        e1 = self.cur
        self.br(l2)
        self.place(l2)
        ph = Ins("phi", "bool", "")
        self.incoming(ph, "false", e0)
        self.incoming(ph, tv, e1)
        flags = self.select(self.phi(ph), Val("2", "int"), Val("0", "int"))
    else:
        flags = self.select(self.truth(v), Val("2", "int"), Val("0", "int"))
    code = "0"
    if v.t == "int" or v.t == "bool" or v.t == "None" or v.t == BIG:
        flags = self.scalar('or', [Val(flags, "int"), Val("4", "int")])
        code = self.big_status(v).v if v.t != "None" else "0"  # (a promoting int's: bigints.py)
    elif is_sopt(v.t) and (unopt(v.t) == "int" or unopt(v.t) == "bool" or v.t == BIGOPT):
        flags = self.scalar('or', [Val(flags, "int"), Val("4", "int")])
        code = self.big_status(v).v if v.t == BIGOPT else self.optint(v, "0")
    if how != 0:
        flags = self.scalar('or', [Val(flags, "int"), Val(str(how), "int")])
    made = Val(self.rt("pys_exc_make", "ptr", [f"ptr {c.v}", "i64 1", f"ptr {s}", f"ptr {r}", f"i64 {flags}", f"i64 {code}"]), "exc")
    return kept_args(self, made, "Exception", vals)  # (an object of the program's class keeps its own: exc_keep)

def gen_exc_ctors(self) -> int:
    # the functions that make an object of each class of the program used as a value (xvals) from
    # the arguments of a call of a class object (none, or one of the type that each form of call,
    # xsigs, has: exc_call), compiled as the program's other functions are, until no more come:
    # a class whose __init__ takes another number of arguments raises CPython's TypeError
    # instead, and one whose __init__ takes another type has none (pys_exc_make raises). A class
    # whose objects are made is one where type() of an exception it may be became a class object
    # (xtypes). How many forms and classes have been seen
    for sig in [x for x in self.xsigs]:
        for c in self.exc_ctor_classes():
            key = f"{self.xsigs[sig]}.{c}"
            if key in self.xctors:
                continue
            ci = self.classes[c]
            init = ci.methods["__init__"] if "__init__" in ci.methods else None
            if ci.bad != "" or (sig != "" and init is not None and len(init.ptypes) > 1 and init.vararg != 1 and 1 not in init.joins and not self.exc_ctor_takes(sig, init.ptypes[1])):
                # (a class Pystachy cannot make, or whose __init__'s first argument has another type;
                # not one that its constructions type, whose join takes this one or reports it:
                # exc_join_call)
                self.xctors[key] = False
                continue
            line = ci.node.line
            noann = mk("noann", "", line, [])
            f = FnInfo(short(c), f"@x.mk.{key}", mk("def", short(c), line, [noann, noann, mk("block", "", line, [])]), "")
            f.params = ["a"] if sig != "" else []
            f.ptypes = [sig] if sig != "" else []
            f.defaults = [noann] if sig != "" else []
            f.dglob = [""] if sig != "" else []
            f.ret = "exc"
            bad = self.exc_ctor_arity(c, 1 if sig != "" else 0)
            self.xctors[key] = True
            if bad != "":
                body = [mk("raise", "", line, [mk("call", "", line, [mk("name", "TypeError", line, []), mk("str", bad, line, [])])])]
            else:
                body = [mk("return", "", line, [mk("excobj", c, line, [mk("name", "a", line, [])] if sig != "" else [])])]
            put_kids(f.node.kids[2], body)
            self.function(f, body)
    return len(self.xctors)

def gen_exc_ctor_classes(self) -> list[str]:
    # the classes of the program that a class object called may be of: those used as values, and
    # those whose objects are made that derive from a class whose objects' type() became one
    out = [x for x in self.xvals]
    for c in self.xcls:
        if c not in self.xvals and ("exc" in self.xtypes or len([t for t in self.xtypes if self.derives(c, t)]) > 0):
            out.append(c)
    return out

def gen_exc_ctor_takes(self, t: str, p: str) -> bool:
    # can an argument of type t be passed for a parameter of type p ("": a template's)
    u = unopt(p)
    if p == "" or t == p or self.widens(t, p) or (is_opt(p) and (t == "None" or t == u or self.widens(t, u))):
        return True
    return (u in self.classes and t == "None") or (is_union(u) and t in umembers(u))

def gen_exc_ctor_arity(self, c: str, n: int) -> str:
    # CPython's TypeError where class c's __init__ cannot take n positional arguments, or ""
    init = self.classes[c].methods["__init__"] if "__init__" in self.classes[c].methods else None
    if init is None:
        return ""  # (BaseException's: any)
    q = f"{short(init.cls)}.__init__()"
    npos = len(init.params) if init.npos < 0 else init.npos
    if n + 1 > npos and init.vararg < 0:
        return f"{q} takes {npos} positional argument{'s' if npos != 1 else ''} but {n + 1} were given"
    for kw in [False, True]:
        # (the positional parameters that no argument fills and that have no default, then the
        # keyword-only ones)
        miss = [init.params[j] for j in range(n + 1, len(init.params)) if j < len(init.defaults) and init.defaults[j].kind == "noann" and j != init.vararg and j != init.kwarg and (init.npos >= 0 and j >= init.npos) == kw]
        what = "keyword-only" if kw else "positional"
        if len(miss) == 1:
            return f"{q} missing 1 required {what} argument: '{miss[0]}'"
        if len(miss) > 1:
            names = ", ".join([f"'{x}'" for x in miss[:-1]]) + f" and '{miss[-1]}'"
            return f"{q} missing {len(miss)} required {what} arguments: {names}"
    return ""

def gen_exc_tables(self) -> None:
    # each form of call of a class object's table of the functions exc_ctors compiled, for
    # runtime.c's pys_exc_ctor: {ExcClass, function} pairs, ended by NULL
    for sig in self.xsigs:
        d = Data("callable", f"@x.mk.{self.xsigs[sig]}")
        for c in self.exc_ctor_classes():
            key = f"{self.xsigs[sig]}.{c}"
            if key in self.xctors and self.xctors[key]:
                d.refs.append(f"@x.{c}")
                d.refs.append(f"@x.mk.{key}")
        d.refs.append("null")
        d.refs.append("null")
        self.consts.append(d)


# An exception class of the program whose __init__ has parameters without annotations was an
# error ("needs a type annotation"): exception classes are no class templates, as their objects
# are raised, caught and printed by one class. Instead, one class takes each such parameter's
# type from what the program's constructions pass it (a raise E(...), an E(...) call, a call of
# the class object, a subclass's super().__init__(...)), joined across the program's passes as a
# join's hint types a location (unions.join_hint). The first pass declares the parameter
# untyped and leaves __init__ uncompiled (lazy) until a construction gives it a type
# (exc_join_call): the join's, for the rest of that pass too, which the join ends (Rejoin), so
# that the constructions and field reads after it compile as the next pass compiles them, which
# declares the class with the joined types, as if annotated. No construction is left out of a
# pass that may be the last: a type wider than the pass compiled the class with ends it where
# it is found. A type that no join holds is an error naming both sites; a parameter that no
# compiled construction reaches keeps the error it had (exc_unjoined). Dry runs record no join,
# and a library's class is no such class.
def gen_exc_join_key(self, cls: str, d: Node, param: str) -> str:
    # (declare_fn) the hint that gives parameter param of def d, a method of class cls, its type,
    # where d is the __init__ of one of the main program's exception classes, or ""
    ci = self.classes.get(cls, None)
    if ci is None or ci.exc == "" or ci.mod != "" or d.s != "__init__" or self.rtmode or self.lib:
        return ""
    return f"excinit:{self.stable(cls)}.{param}"


def gen_join_param(self, a: str, b: str) -> str:
    # the type of a parameter that holds values of types a and b, as a join of its
    # constructions gives it (exc_join_call), or "" where none does. It joins one type with
    # itself, a 64-bit int with a promoting one (BIG, which holds it: bigints.py), scalars (int,
    # float, bool, str, or a union of them) into their union, as an unannotated local's values
    # join (union_type), None with a class (whose type holds None) or with such a scalar, a
    # list, a dict or a tuple (that type | None), and such an optional with what its type joins.
    # It refuses the rest, two classes and a class or a container with another type among them:
    # an annotation decides those
    if a == b:
        return a
    if (a == "int" and b == BIG) or (a == BIG and b == "int"):
        return BIG
    if a == "None" or b == "None":
        x = b if a == "None" else a
        if x in self.classes or is_opt(x):
            return x
        if x in ["str", "int", BIG, "float", "bool"] or is_list(x) or is_dict(x) or is_tuple(x) or self.scalar_union(x):
            return f"opt[{x}]"
        return ""
    if is_opt(a) or is_opt(b):
        u = self.join_param(unopt(a) if is_opt(a) else a, unopt(b) if is_opt(b) else b)
        return "" if u == "" or u == "None" or is_opt(u) else u if u in self.classes else f"opt[{u}]"
    scalars = ["int", "float", "bool", "str"]
    if (a in scalars or self.scalar_union(a)) and (b in scalars or self.scalar_union(b)):
        u = self.union_type([a, b])
        return "" if u.startswith("!") else u
    return ""


def gen_exc_join_call(self, f: FnInfo, vals: list[Val]) -> bool:
    # (call_fn) a call of f, an exception class's __init__ with parameters its constructions
    # type (declare_fn: FnInfo.joins), with arguments vals as they are: each such argument is
    # converted to its parameter's type where that holds it; else its type joins the parameter's
    # (join_param, Gen.newhints, with the construction that first gave it), which a parameter
    # without one yet takes for the rest of this pass, the join's last, and a wider type ends this
    # pass at once (Rejoin), as the class was compiled for a narrower one. True only in a dry run,
    # which records no join and leaves the call out: it emits nothing. Errors: a type that no
    # join holds with the parameter's, naming both constructions and the annotation; an argument
    # of no type yet (an empty display's) for a parameter without one, and on the last pass, which
    # has none after it, a parameter without a type (both as it was, where it had no annotation)
    # or one that needs another join
    for j in f.joins:
        key = f.joins[j]
        t = vals[j].t
        cur = f.ptypes[j]
        if cur != "" and (t == cur or "?" in t or self.join_param(cur, t) == cur):
            vals[j] = self.pcoerce(vals[j], cur, f, j)
            continue
        if self.drying > 0:
            return True
        if cur == "" and (self.last_pass() or t == "" or "?" in t):
            self.err(f"parameter '{f.params[j]}' of '{f.name}' needs a type annotation")
        prev = self.newhints.get(key, cur)
        joined = t if prev == "" else self.join_param(prev, t)
        if joined == "" or self.last_pass():
            site = self.newhints.get("excsite:" + key, self.hint("excsite:" + key, "?"))
            both = f"{typestr(prev)} | {typestr(t)}" if prev != "None" and t != "None" else f"{typestr(prev if t == 'None' else t)} | None"
            self.err(f"parameter '{f.params[j]}' of {short(f.cls)}.__init__() needs a type annotation: it is passed {typestr(t)} here and {typestr(prev)} at {site}, which no one type of an unannotated parameter holds; annotate it, as in {f.params[j]}: {both}")
        self.newhints[key] = joined
        if "excsite:" + key not in self.newhints and not self.hint_has("excsite:" + key):
            self.newhints["excsite:" + key] = where(self.line)
        if cur != "":
            raise Rejoin()  # (the next pass compiles the class with the join)
        self.set_param(f, "ptypes", j, joined)  # (logged: a body compiled again from before it gives it back)
        vals[j] = self.pcoerce(vals[j], joined, f, j)
    return False


def gen_exc_pending(self) -> str:
    # the error, as "line|message", of the first parameter of an exception class's __init__ that
    # its constructions type (exc_join_call) and that has no type yet: the one its declaration
    # reported where it had no annotation (FnInfo.joinwhy), or ""
    for ci in self.classes.values():
        f = ci.methods.get("__init__", None)
        if f is not None and f.cls == ci.name:
            for j in f.joinwhy:
                if f.ptypes[j] == "":
                    return f.joinwhy[j]
    return ""


def gen_exc_unjoined(self) -> None:
    # (the end of a pass) the error of a parameter of an exception class's __init__ that has no
    # type yet (exc_pending), where no join of this pass gives one (nor can a later pass): no
    # compiled construction passes it, and it needs its annotation, as it did before
    if len(self.newhints) > 0 and not self.last_pass():
        return
    why = self.exc_pending()
    if why != "":
        self.line = int(why[: why.find("|")])
        self.making = []
        self.err(why[why.find("|") + 1 :])


def makes_exc(n: Node, names: dict[str, bool], inits: bool) -> bool:
    # whether code n calls a class that names gives, as C(...) (or, where inits, a method's
    # super().__init__(...) or B.__init__(...)), but in the functions and classes it defines
    if n.kind == "call" and len(n.kids) > 0:
        c = n.kids[0]
        if c.kind == "name" and c.s in names:
            return True
        if inits and c.kind == "attr" and c.s == "__init__":
            return True
    if n.kind == "def" or n.kind == "lambda" or n.kind == "class" or n.kind == "subclass":
        return False
    for k in n.kids:
        if makes_exc(k, names, inits):
            return True
    return False


def gen_exc_join_early(self, m: FnInfo) -> None:
    # (field_early) m, the __init__ of an exception class whose parameters its constructions type
    # (exc_join_call) and that have no type yet, would be compiled for the type of a field that
    # code reads before any construction was compiled: the functions and methods that make
    # objects of the class (or of a class deriving from it) are compiled first, as field_early
    # compiles those that store a field, so that their joins type the parameters (and field_early
    # then compiles m with them). Not templates, nor what is compiled or being compiled
    key = "join " + m.cls
    if key in self.fieldbusy:
        return
    self.fieldbusy[key] = True
    try:
        exc_join_compile(self, m)
    finally:
        del self.fieldbusy[key]


def exc_join_compile(self, m: FnInfo) -> None:
    # (exc_join_early) the functions and methods compiled for the types of m's parameters
    names: dict[str, bool] = {}
    for c in self.classes.values():
        if c.exc != "" and self.derives(c.name, m.cls):
            names[c.name] = True
    fs: list[FnInfo] = [f for f in self.funcs.values()]
    for c in self.classes.values():
        if c.name not in self.tmpl and c.origin == "":
            fs.extend([x for x in c.methods.values() if x.cls == c.name])
    for f in fs:
        if f.generic or f.bad != "" or f.ll in self.compiled or f.node.kind != "def" or len(f.node.kids) < 3 or f is m:
            continue
        if len([j for j in f.joins if f.ptypes[j] == ""]) > 0:
            continue  # (one waiting for its own constructions' types: a later pass compiles it)
        if not makes_exc(f.node.kids[2], names, f.cls in names and f.name == "__init__") or self.unready(f.node.kids[2], f.mod, {}):
            continue
        self.making.append(f"compiling {short(f.name) if f.cls == '' else short(f.cls) + '.' + f.name}() for the types of {short(m.cls)}.__init__()'s parameters at {where(self.line)}")
        fr = self.save()
        self.nonecmp = False
        self.modlevel = False
        self.lenient = False
        self.function(f, f.node.kids[2].kids)
        self.restore(fr)
        self.making.pop()
