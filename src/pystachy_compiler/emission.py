"""Emission component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.utils import is_union, unionnames
from src.pystachy_compiler.bigints import narrows
from src.pystachy_compiler import diagnostics
from src.pystachy_compiler.builtin_bases import bfamily_retry
from src.pystachy_compiler.diagnostics import LISTSTUBS, NONEUSES, STRICT, STUBS, ClassBoxes, NeedHierarchy, NeedSelectors, Rejoin, fail, int_lists, stub_key
from src.pystachy_compiler.names import short
from src.pystachy_compiler.ircheck import CONSTRAINT_PARTS, held_none, native_type, placeholder, ref_type, value_view
from src.pystachy_compiler.ir import slot_register
from src.pystachy_compiler.specs import NONE_ITEM, NONEVAR, OP_OPERAND_TYPES, OP_RESULT_TYPE, OP_TEMPS
from src.pystachy_compiler.frames import Frame
from src.pystachy_compiler.syntax import shared
from src.pystachy_compiler.ir import Blk, Data, IFn, Ins, Val, labelname, pointee_type, rename_loops, tmpname, one_num, value_definitions
from src.pystachy_compiler.specs import BIGOPT, CHECKED, EMPTYFS, LIST_READS, LIST_WRITES, NARROWED, PATH_OPS, RTL, RTPTR, RTRECORDS, RTSYM, STR_HEADER_SIZE, TEXT_OPS
from src.pystachy_compiler.unions import FLOATAT, MEMBERAT
from src.pystachy_compiler.utils import (
    RT_VARS,
    RtFn,
    elem,
    identity_abi,
    is_fset,
    is_opt,
    is_sopt,
    is_tuple,
    is_vtuple,
    list_read_error,
    list_write_error,
    numeric_identity,
    optnames,
    runtime_decl,
    rt_bind,
    rt_generic,
    rt_open,
    rt_operand_order,
    rt_subst,
    rt_var_at,
    rtsym,
    same_kind,
    selem,
    targs,
    typestr,
    unopt,
    lt,
    rt_field,
)


def gen_err(self, msg: str, marks: dict[str, str] | None = None) -> None:
    # marks: the selectors that compiling the program again with may avoid this error, which no
    # other retry below explains (templates.py's selector_fail)
    said = msg  # (as a declaration's deferred error spells it: bad_declaration)
    gen_err_retry(self, msg, marks)
    why = self.exc_pending()
    if why != "" and why[why.find("|") + 1 :] != msg:
        # (an error of a pass that has not typed a parameter of an exception class's __init__ by
        # its constructions, exc_join_call: the error that its declaration reported first where it
        # had no annotation, as before)
        msg = why[why.find("|") + 1 :]
        said = msg
        self.line = int(why[: why.find("|")])
        self.making = []
    if len(self.making) > 0:
        # an error in a template's function: say which call made it compile
        for i in range(len(self.making) - 1, -1, -1):
            msg += ("; " if i < len(self.making) - 1 else " (") + self.making[i]
        msg += ")"
    if self.hint_has(FLOATAT):
        # (an error of a pass after a join of a location annotated float, which may come of the
        # union it holds now: float_takes)
        msg += f" (note: what is annotated float and was given an int at {self.hint(FLOATAT)} holds an int | float; a float there, as in 1.0 or float(x), keeps it a float)"
    if self.hint_has(MEMBERAT):
        # (and of one annotated int or str, given an enum member: ann_takes)
        at = self.hint(MEMBERAT).split("|")
        kept = "an int" if at[1] == "int" else "a str"
        msg += f" (note: what is annotated {at[1]} and was given a member of {short(at[2])} at {at[0]} holds {at[1]} | {short(at[2])}, as CPython's does; its .value there keeps it {kept})"
    if "opt[" in msg or "union[" in msg:
        msg = optnames(unionnames(msg))
    for name in self.recursive:
        # (a recursive alias's edge is the alias, as typestr writes it; the message may quote the
        # program's text, getattr(o, "rec[1]"), which only an alias's own name could match)
        msg = msg.replace("rec[" + name + "]", short(name))
    fail(msg, self.line, self.making, bad_declaration(self, said) if diagnostics.FALLBACK else 0)


def gen_err_retry(self, msg: str, marks: dict[str, str] | None) -> None:
    # what an error msg here asks for before it is reported, raised: an attempt declined, or the
    # function, the pass or the program compiled again otherwise, which may avoid the error.
    # It returns where nothing may, for gen_err to report the error
    if self.xtry != "":
        key = f"narrow:{self.fnkey(self.curfn)}:" if self.curfn is not None else ""
        if key != "" and self.xtry.startswith(key):
            # (an error after a narrowing attempt of this function began, where a test on a later
            # line has since left a narrowing that no pass asked for yet (ncand), as a second
            # match statement's class pattern may: the error may be what the last of those
            # narrows, which it asks for first, keeping the attempt. An error that stays declines
            # the last attempt made, as this does where none is left to ask for)
            began = int(self.xtry[len(key):].split(":")[0])
            want = [c for c in self.ncand if c.startswith(key) and int(c[len(key):].split(":")[0]) > began and not self.is_wanted(c) and not self.is_declined(c)]
            if len(want) > 0:
                self.newwant[want[len(want) - 1]] = True
                raise Rejoin()
        # A comparison specialization may decline on the next pass. An unsupported
        # iteration protocol instead gets an explicit runtime-error arm; unused
        # methods must not make an otherwise accepted program fail to compile.
        self.newx[self.xtry] = True
        if self.xtry.startswith("tuple-loop:") and "why:" + self.xtry not in self.newhints:
            # (the first error of a loop over a tuple display compiled as a list display, which the
            # tuple's rejection on the next pass names: statements.py's for_)
            self.newhints["why:" + self.xtry] = msg
        if self.xtry.startswith("narrow:"):
            # (nor may a declined narrowing's union type storage on the next pass: this pass's
            # joins are found again where they are not its, see narrows)
            self.newhints = {}
        raise Rejoin()
    pending = [k[8:] for k in self.nonereads if k.startswith("pending ")]
    if len(pending) > 0 and not self.last_pass():
        # (an error after a field was read provisionally, before the store that types it was
        # compiled (declarations.none_field): it may come of that read, which the next pass
        # reports where it is, as an error, with the remedy it names)
        for k in pending:
            self.newhints["none-field-strict:" + self.stable(k[: k.rfind(".")]) + k[k.rfind("."):]] = "1"
        raise Rejoin()
    if len(self.newhints) > 0 and not self.last_pass():
        raise Rejoin()  # (an error after a join may come of the narrower type it widens: see Rejoin)
    if self.declined_here > 0:
        raise Rejoin()  # (or of an attempt that a function declined where it was made: redeclined)
    if len(self.replaying) > 0:
        raise Rejoin()  # (or of joins a body is compiled again with, which the next pass compiles with too: joins_again)
    if self.newlate:
        # (or of a hierarchy that code made a specialization of a class in, late_sub: the next pass
        # makes it before code is compiled, and reports the error if it stays)
        raise NeedHierarchy()
    if len(self.clsused) > 0:
        # (it may come of a class read as a typed class object where a module that opts in to
        # dynamic Any, and names no type[C], made a class box of it before: compiled again so,
        # see ClassBoxes, which then retries a hierarchy or a narrowing below as before)
        raise ClassBoxes()
    self.retry_hierarchy(msg)
    if len(self.ncand) > 0 and self.curfn is not None:
        # (an error that no join or hierarchy explains, in a function whose isinstance() tests of
        # class tuples narrowed nothing (see narrows): the function is compiled again narrowing
        # them, where it started (wanted_at), or else the program's next pass, as the error may
        # come of x's base type there; an error then declines them, above, and this error is
        # reported by a pass that compiled with them from its start)
        key = f"narrow:{self.fnkey(self.curfn)}:"
        want = [c for c in self.ncand if c.startswith(key) and not self.is_wanted(c) and not self.is_declined(c)]
        if len(want) > 0:
            for c in want:
                self.newwant[c] = True
            raise Rejoin()
    if self.wanted_here > 0:
        raise Rejoin()  # (or of narrowings that a function's error asked for where it was compiled: wanted_at)
    if marks is not None and len(marks) > 0 and not diagnostics.TRIAL and not self.rtmode:
        # (a template whose returns join to no type, where its parameters' literal arguments may
        # choose which run: the next pass compiles an instance for each call's literals, whose
        # error, if any, is reported then. Not in a pass that keeps optional imports' except
        # clauses (TRIAL), whose errors start the program again without them, as before)
        self.fact_read("selectors")
        for key in marks:
            self.selectors[key] = marks[key]
        raise NeedSelectors()
    bfamily_retry(self)


def gen_err_ends(self, msg: str) -> bool:
    # whether an error msg here, outside an attempt, would end the compilation, for a conversion
    # that is made only there (conversions.py's union of classes as their base class), so that a
    # program that compiled without it compiles as before: it raises what the error would ask
    # for (gen_err_retry), and is False where the driver would start the program again instead
    # (fail), which the error that the caller then reports makes it do
    gen_err_retry(self, msg, None)
    if diagnostics.TRIAL:
        return False
    cause = bad_declaration(self, msg) if diagnostics.FALLBACK else 0
    return (cause == 0 or diagnostics.fallback_file(cause) == "") and diagnostics.fallback_file(self.line) == ""


def bad_declaration(self, msg: str) -> int:
    # the line of the class, function or method of the program that was found unsupported where it
    # was declared and whose error, msg, code reports where it uses it (a .bad); 0 if none is. A
    # module falls back to dynamic Any for it (diagnostics.fail's cause, #1529)
    for ci in self.classes.values():
        if ci.bad == msg:
            return ci.node.line
        for m in ci.methods.values():
            if m.bad == msg:
                return m.node.line
    for f in self.funcs.values():
        if f.bad == msg:
            return f.node.line
    return 0

def gen_save(self) -> Frame:
    fr = Frame(self.curfn, self.fn, self.blk)
    fr.ltype = self.ltype
    fr.lreg = self.lreg
    fr.gdecl = self.gdecl
    fr.assigned = self.assigned
    fr.compvars = self.compvars
    fr.loops = self.loops
    fr.exits = self.exits
    fr.wdepth = self.wdepth
    fr.handler = self.handler
    fr.excs = self.excs
    fr.shadows = self.shadows
    fr.lcs = self.lcs
    fr.lct = self.lct
    fr.lcsoft = self.lcsoft
    fr.ret = self.ret
    fr.retann = self.retann
    fr.nn = self.nn
    fr.dynints = self.dynints
    fr.dyntested = self.dyntested
    fr.selfname = self.selfname
    fr.uflags = self.uflags
    fr.lflag = self.lflag
    fr.iflag = self.iflag
    fr.appends = self.appends
    fr.owned = self.owned
    fr.idbox = self.idbox
    fr.idstores = self.idstores
    fr.cells = self.cells
    fr.nlw = self.nlw
    fr.nonevars = self.nonevars
    fr.nonesites = self.nonesites
    fr.nonepending = self.nonepending
    fr.narrowed = self.narrowed
    fr.preadn = self.preadn
    fr.preadv = self.preadv
    fr.preads = self.preads
    fr.preadb = self.preadb
    fr.pdoms = self.pdoms
    fr.psess = self.psess
    fr.pfield = self.pfield
    fr.lkk = self.lkk
    fr.branch = self.branch
    fr.modlevel = self.modlevel
    fr.lenient = self.lenient
    fr.drying = self.drying
    fr.carried = self.carried
    fr.nonecmp = self.nonecmp
    fr.fieldcmp = self.fieldcmp
    fr.rolex = self.rolex
    fr.cmpnode = self.cmpnode
    fr.stkkey = self.stkkey
    fr.reflcopies = self.reflcopies
    fr.stmtexpr = self.stmtexpr
    fr.dmemo = self.dmemo
    fr.n = self.n
    fr.cur = self.cur
    fr.term = self.term
    fr.line = self.line
    return fr

def gen_restore(self, fr: Frame) -> None:
    self.curfn = fr.curfn
    self.fn = fr.fn
    self.blk = fr.blk
    self.ltype = fr.ltype
    self.lreg = fr.lreg
    self.gdecl = fr.gdecl
    self.assigned = fr.assigned
    self.compvars = fr.compvars
    self.loops = fr.loops
    self.exits = fr.exits
    self.wdepth = fr.wdepth
    self.handler = fr.handler
    self.excs = fr.excs
    self.shadows = fr.shadows
    self.lcs = fr.lcs
    self.lct = fr.lct
    self.lcsoft = fr.lcsoft
    self.ret = fr.ret
    self.retann = fr.retann
    self.nn = fr.nn
    self.dynints = fr.dynints
    self.dyntested = fr.dyntested
    self.selfname = fr.selfname
    self.uflags = fr.uflags
    self.lflag = fr.lflag
    self.iflag = fr.iflag
    self.appends = fr.appends
    self.owned = fr.owned
    self.idbox = fr.idbox
    self.idstores = fr.idstores
    self.cells = fr.cells
    self.nlw = fr.nlw
    self.nonevars = fr.nonevars
    self.nonesites = fr.nonesites
    self.nonepending = fr.nonepending
    self.narrowed = fr.narrowed
    self.preadn = fr.preadn
    self.preadv = fr.preadv
    self.preads = fr.preads
    self.preadb = fr.preadb
    self.pdoms = fr.pdoms
    self.psess = fr.psess
    self.pfield = fr.pfield
    self.lkk = fr.lkk
    self.branch = fr.branch
    self.modlevel = fr.modlevel
    self.lenient = fr.lenient
    self.drying = fr.drying
    self.carried = fr.carried
    self.nonecmp = fr.nonecmp
    self.fieldcmp = fr.fieldcmp
    self.rolex = fr.rolex
    self.cmpnode = fr.cmpnode
    self.stkkey = fr.stkkey
    self.reflcopies = fr.reflcopies
    self.stmtexpr = fr.stmtexpr
    self.dmemo = fr.dmemo
    self.n = fr.n
    self.cur = fr.cur
    self.term = fr.term
    self.line = fr.line

def gen_tmp(self) -> str:
    self.n += 1
    return tmpname(self.n)

def gen_label(self) -> str:
    self.n += 1
    return labelname(self.n)


def gen_add(self, i: Ins) -> None:
    # code after a terminator (dead code) goes to a block of its own. i takes the line being
    # compiled (Ins.line), as jump's branch and slot's entry storage do
    if self.term:
        self.place(self.label())
    i.line = self.line
    i.t = shared(i.t)  # (the function's IR keeps these until lowering: syntax.SHARED)
    i.s = shared(i.s)
    for a in i.a:
        a.t = shared(a.t)
        a.v = shared(a.v)
    if i.op in PATH_OPS:
        self.path_event(i, PATH_OPS[i.op])  # (what a narrowed attribute path's facts do not outlast: unions.py)
    self.blk.code.append(i)

def gen_put(self, i: Ins, k: int) -> None:
    # add i, which defines k values, numbered as k separate instructions would have been (one
    # value: the shared list of its number, one_num, which nothing appends to)
    self.n += 1
    i.r = one_num(self.n) if k == 1 else [self.n]
    self.add(i)
    for _ in range(k - 1):
        self.n += 1
        i.r.append(self.n)


def gen_mem_load(self, a: Val) -> Val:
    # Read a native value through its typed address &T. LLVM alone selects its spelling.
    if not a.t.startswith("&"):
        fail(f"internal error: mem.load through {a.v} of type {a.t}, which is no address", 0)
    i = Ins("mem.load", pointee_type(a.t), "")
    i.a = [a]
    self.put(i, 1)
    if a.v.startswith("@g.") and placeholder(a.t):
        self.fn.build.settle = True  # (a module global that only an empty container or None gave a type yet)
        self.fn.build.closed[a.v] = True
    return Val(tmpname(i.r[0]), i.t)

def gen_mem_store(self, a: Val, v: Val) -> None:
    if not a.t.startswith("&"):
        fail(f"internal error: mem.store through {a.v} of type {a.t}, which is no address", 0)
    i = Ins("mem.store", "", "")
    i.a = [a, v]
    self.add(i)
    if a.v.startswith("@g.") and placeholder(a.t):
        self.fn.build.settle = True  # (a module global that only an empty container or None gave a type yet)
        self.fn.build.closed[a.v] = True

def gen_place(self, l: str) -> None:
    if not self.term:
        self.jump(l)
    self.blk = Blk(l)
    self.blk.handler = self.handler
    self.fn.blocks.append(self.blk)
    self.cur = l
    self.term = False

def gen_jump(self, l: str) -> None:
    i = Ins("br", "", "")
    i.line = self.line
    i.b = [l]
    self.blk.code.append(i)

def gen_slot(self, i: Ins) -> None:
    # add slot op i to the function's entry storage, numbered by the caller: like any op, it takes
    # the line being compiled, which binds its variable first (a parameter's: the def's line)
    i.line = self.line
    self.fn.slots.append(i)

def gen_br(self, l: str) -> None:
    if not self.term:
        self.jump(l)
        self.term = True

def gen_cbr(self, c: str, a: str, b: str) -> None:
    i = Ins("cbr", "", "")
    i.a = [Val(c, "bool")]
    i.b = [a, b]
    self.add(i)
    self.term = True

def gen_switch(self, v: Val, cases: list[str], to: list[str], other: str) -> None:
    # go to to[j] where int v is cases[j], distinct int literals, else to other
    i = Ins("switch", "", "")
    i.a = [v] + [Val(c, "int") for c in cases]
    i.b = [other] + to
    self.add(i)
    self.term = True

def gen_ret_(self, v: Val) -> None:
    # return v (of type None: return nothing)
    if identity_abi(self.curfn) and numeric_identity(v.t) and self.idhere():
        # Fresh arithmetic needs no box until its caller observes identity. An existing
        # binding/constant keeps its box, including the defining module's constant pool.
        b = Val(v.idfrom, "dyn") if v.idfrom != "" else self.dyn_id_held(v) if v.idslot != "" else self.dyn_id_box(v) if v.lit or v.t not in ["int", "int+", "float"] else Val("null", "dyn")
        self.mem_store(Val("%idret", "&dyn"), b)
    i = Ins("ret", "", "")
    if v.t != "None":
        i.a = [v]
    self.add(i)
    self.term = True

def gen_returned_none(self) -> bool:
    # has the template's function being compiled returned None before it was known what it
    # returns (a ret.none op)
    for b in self.fn.blocks:
        for x in b.code:
            if x.op == "ret.none":
                return True
    return False

def gen_unreachable(self) -> None:
    self.add(Ins("unreachable", "", ""))
    self.term = True

def gen_incoming(self, ph: Ins, v: str, l: str) -> None:
    # the value v of phi ph when control comes from block l
    if len(ph.b) == 0:
        ph.a = []
        ph.b = []
    ph.a.append(Val(v, ph.t))
    ph.b.append(l)

def gen_phi(self, ph: Ins) -> str:
    self.put(ph, 1)
    return tmpname(ph.r[0])

def gen_select(self, c: str, x: Val, y: Val) -> str:
    # c ? x : y, where x and y have the same type
    i = Ins("select", x.t, "")
    i.a = [Val(c, "bool"), x, y]
    self.put(i, 1)
    return tmpname(i.r[0])

def gen_cast(self, v: Val, t: str, kind: str) -> Val:
    # v read as a t: a cast op of kind (specs.CAST_KINDS), which lowering erases, so that its uses
    # read v (IRModule.erase_casts). Until its function is complete it is numbered below zero, by a
    # count that only needs to tell casts apart (no frame keeps it, and dry() may use numbers
    # it drops); number_casts then numbers the function's casts after its last value, so that
    # no other value's number, and so no LLVM name, changes
    self.ncasts += 1
    i = Ins("cast", t, kind)
    i.a = [v]
    i.r = one_num(-self.ncasts)
    self.add(i)
    return Val(tmpname(-self.ncasts), t)

def gen_number_casts(self) -> None:
    # number the casts of the function being completed (gen_cast) after its last value, in the
    # order of its blocks, and name them so in their operands and in its loops' values
    names: dict[str, str] = {}
    for b in self.fn.blocks:
        for i in b.code:
            if i.op == "cast" and len(i.r) == 1 and i.r[0] < 0:
                self.n += 1
                names[tmpname(i.r[0])] = tmpname(self.n)
                i.r = one_num(self.n)
                self.fn.casts.append(self.n)
    if len(names) == 0:
        return
    for b in self.fn.blocks:
        for i in b.code:
            for j in range(len(i.a)):
                if i.a[j].v in names:
                    i.a[j] = i.a[j].renamed(names[i.a[j].v])  # (a new Val: ir.OPERANDS)
    rename_loops(self.fn, names)
    for lp in self.fn.loops:
        for k in range(len(lp.idx)):
            if lp.idx[k] in names:
                lp.idx[k] = names[lp.idx[k]]

def gen_rt(self, name: str, ret: str, args: list[str], x: str = "", t: str = "") -> str:
    # an rt op: a call of runtime function name (its LLVM symbol), whose LLVM result type is
    # ret, with args "<LLVM type> <value>", which must be what its RUNTIME entry says. (In
    # runtime mode, a function that runtime.py defines is called the same way: it is defined,
    # not declared, with RUNTIME's types, which Gen.function checks.) x: the descriptor of the
    # keys a dict or set op hashes (key_fx), for its U?; t: its result's type, where that holds a
    # type variable that no operand binds (a new list's items): an instance of its signature's.
    # Its operands have the signature's types until Gen.instantiate gives them their values'.
    if not self.rtmode:
        if name == "pys_chr":
            name = "pys_text_chr"
        elif name in TEXT_OPS:
            name = TEXT_OPS[name]
    if self.rtmode and "@" + name == self.curfn.ll:
        self.err(f"{name}() implements an operation that it uses: write it without that operation")
    k = self.runtime(name)
    ts = self.rtfns[k].sig
    ll = self.rtfns[k].ll
    if k == "setrecursionlimit":
        self.fn.setslimit = True  # (it compares the depth word with the new limit: Gen.recursionscope)
    if k in NARROWED and int_lists():
        # (a list of ints that may hold promoting ints past 64 bits, which it reads as 64-bit ints,
        # and the dict whose values it reads so)
        for j in range(min(len(args), len(ts) - 1)):
            if ts[j + 1].startswith("list["):
                self.rt("pys_list_narrow", "void", [args[j]])
            elif ts[j + 1] == "S" and k.startswith("dict."):
                self.rt("pys_dict_narrow", "void", [args[j]])
    ok = ret == ll[0] and len(args) == len(ll) - 1
    if t != "" and not rt_bind(ts[0], t, {}, True):
        fail(f"internal error: {name} given the result type {t}, which is no instance of {ts[0]}", 0)
    i = Ins("rt", ts[0] if t == "" else t, k)
    i.a = []
    i.x = x
    for j in range(len(args) if ok else 0):
        sp = args[j].find(" ")
        # (its type as ll's, read in place: no slice of each argument, #1181)
        ok = ok and (args[j][:sp] == ll[j + 1] if sp < 0 else sp == len(ll[j + 1]) and args[j].startswith(ll[j + 1]))
        v = args[j][sp + 1 :]
        i.a.append(Val(v, ts[j + 1]))
        if ts[j + 1] == "#":
            # the descriptor: a string constant, whose text gives the op its static type (and so U?)
            if not v.startswith("@s."):
                fail(f"internal error: {name} called with the descriptor {v}, which is no string constant", 0)
            i.x = self.strvals[int(v[3:])]
    if not ok:
        fail(f"internal error: {name} called as {ret} ({', '.join(args)}), but RUNTIME declares it as {runtime_decl(k)}", 0)
    if k in LIST_READS:
        fail(f"internal error: {k} needs list_get's concrete storage operands", 0)
    if k in LIST_WRITES:
        fail(f"internal error: {k} needs list_write's concrete storage operands", 0)
    if ret == "void":
        self.add(i)
        return ""
    self.put(i, 1)
    result = tmpname(i.r[0])
    # Native producers of fresh numeric lists have no source boxes to preserve.
    # Establish their item objects before a later copy can alias those objects.
    if self.list_id_kind(ts[0]) != 0:
        self.list_identity(Val(result, ts[0]))
    return result


def gen_instantiate(self, fn: IFn) -> None:
    # Type the runtime calls of fn, once it is built, by what they work on, as a call of a generic
    # function instantiates its signature (docs/typed-ir.md#runtime-calls): the type variables of
    # each rt op's signature (RT_VARS: S its receiver, T, K and V what that holds, U a second
    # value's, R a result's) bind to the result type its builder gave it (gen_rt's t) and to the
    # types of the values its operands read, the receiver's last (instantiate_op). The verifier
    # checks that each op is then an instance of its signature (rt_instance_error). A variable is
    # told from a class of its name (class T) by where it is: the signature's type that the
    # builder left. An op may read a result that a later op defines (where a loop brings it
    # back): another round types it once a round typed that result. Each round costs a pass over
    # fn, so three bound the work; an operand still pending keeps its variables (instance view).
    types: dict[str, str] = {}
    makers: dict[str, str] = {}
    pending: dict[str, bool] = {}  # (results whose type is their signature's, which names a variable)
    found = False
    again = True
    rounds = 0
    while again and rounds < 3:
        again = False
        lates: list[str] = []  # (the pending values that this round's ops read)
        rounds += 1
        for b in fn.blocks:
            for i in b.code:
                if i.op != "rt" or i.s not in self.rtfns or not self.rtfns[i.s].generic:
                    continue
                if not found:
                    value_definitions(fn, types, makers, False)
                    for c in fn.blocks:
                        for x in c.code:
                            if x.op == "rt" and len(x.r) > 0 and x.s in self.rtfns and x.t == self.rtfns[x.s].sig[0] and rt_generic(x.t):
                                pending[tmpname(x.r[0])] = True
                    found = True
                if instantiate_op(i, self.rtfns[i.s].sig, types, pending, lates) and len(i.r) > 0:
                    name = tmpname(i.r[0])
                    types[name] = i.t
                    if name in pending:
                        pending.pop(name)
        for v in lates:
            if v not in pending:
                again = True  # (a value an op read too late has its type now)


def makes_hole(i: Ins) -> bool:
    # does op i make an empty list, dict or set whose type a later use decides (Gen.hole): the
    # type that use gives its hole (Gen.holes) is its result's
    return i.op == "rt" and (i.s == "list.new" or i.s == "dict.new" or i.s == "set.new")


def open_type(t: str, rt: bool, classes: dict[str, bool]) -> bool:
    # does type t leave a part open: a placeholder, or a runtime type variable (RT_VARS) that
    # names no class or, in an rt op's result (rt), any
    if placeholder(t):
        return True
    if not rt_generic(t):
        return False
    for j in range(len(t)):
        if rt_var_at(t, j) and (rt or t[j] not in classes):
            return True
    return False


def fills(pattern: str, t: str, rt: bool, classes: dict[str, bool]) -> bool:
    # is type t, which leaves no part open (open_type: a variable's name in t is a class's),
    # pattern with a type in each open part (rt: as an rt op's result type leaves them)
    if open_type(t, False, classes) or t == "" or t.startswith("%"):
        return False
    if pattern == t:
        return True
    if pattern == "?" or (pattern in RT_VARS and (rt or pattern not in classes)):
        return True
    if pattern == NONEVAR or pattern == NONE_ITEM:
        return held_none(t)  # (T | None, whose None is a null pointer: a class's, an opt[T]'s)
    if pattern[:1] == "*" or pattern[:1] == "&":
        return t[:1] == pattern[:1] and fills(pattern[1:], t[1:], rt, classes)
    h = pattern.find("[")
    if h <= 0 or not pattern.endswith("]") or not t.startswith(pattern[: h + 1]) or not t.endswith("]"):
        return False
    xs = targs(pattern)
    ys = targs(t)
    if len(xs) != len(ys):
        return False
    for j in range(len(xs)):
        if not fills(xs[j], ys[j], rt, classes):
            return False
    return True


def tie_part(i: Ins, j: int) -> list[str]:
    # the parts (ircheck.constraint_parts) of the constraint that the types column of op i's row
    # puts on its operand j (on its result where j < 0), or [] where the row puts none
    if i.op not in OP_OPERAND_TYPES:
        return []
    if j < 0:
        return CONSTRAINT_PARTS[OP_RESULT_TYPE[i.op]] if OP_RESULT_TYPE[i.op] != "" else []
    cs = OP_OPERAND_TYPES[i.op]
    if len(cs) == 0:
        return []
    return CONSTRAINT_PARTS[cs[j] if j < len(cs) else cs[len(cs) - 1]]


def retyped(a: Val, t: str) -> Val:
    # operand a, read at type t
    x = Val(a.v, t)
    x.identity(a)
    x.lit = a.lit
    x.infer_from = a.infer_from
    return x


class Settling:
    # Gen.settle of one function: each value's type and what defines it (ir.value_definitions),
    # the op or slot that does, the ops that read it, the values whose types changed and whose
    # operands are still to follow them, and the open values still to decide
    def __init__(self, fn: IFn, holes: list[str], classes: dict[str, bool], rtfns: dict[str, RtFn], late: bool):
        self.fn = fn
        self.rtfns = rtfns
        self.holes = holes
        self.classes = classes
        self.late = late
        # (a template's function whose return stays open, as each call types its empty result:
        # Gen.typed_empty; what it returns takes no type from a hole that a caller decided)
        self.poly = placeholder(fn.f.ret)
        # (only the values whose definitions leave their types open, as ir.value_definitions types
        # them: no other value's type changes, nor is read here. A placeholder's, and an rt op's
        # result's variable, which before Gen.instantiate only what the frontend decided reaches:
        # a value another op copies one to keeps it, as the instance view reads it)
        self.types: dict[str, str] = {}
        self.makers: dict[str, str] = {}
        self.defs: dict[str, Ins] = {}
        self.readers: dict[str, list[Ins]] = {}
        for i in fn.slots:
            if placeholder(i.t):
                reg = slot_register(i)
                self.types[reg] = i.t if i.k == 2 else "&" + i.t
                self.makers[reg] = "slot"
                self.defs[reg] = i
        for b in fn.blocks:
            for i in b.code:
                if len(i.r) > 0 and (placeholder(i.t) or (i.op == "rt" and rt_generic(i.t))):
                    named: list[int] = []
                    for j in range(len(i.r)):
                        if not (i.op in OP_TEMPS and j in OP_TEMPS[i.op]):
                            named.append(i.r[j])
                    if len(named) == 1:
                        v = tmpname(named[0])
                        self.types[v] = i.t
                        self.makers[v] = i.op
                        self.defs[v] = i
        # (and the operands that read a value whose type is no longer open at a placeholder: a
        # container that Gen.decide_hole typed after a store into its local's slot read it)
        self.closed: list[Ins] = []
        for b in fn.blocks:
            for i in b.code:
                for a in i.a:
                    if a.v in self.defs:
                        if a.v not in self.readers:
                            self.readers[a.v] = []
                        if len(self.readers[a.v]) == 0 or self.readers[a.v][len(self.readers[a.v]) - 1] is not i:
                            self.readers[a.v].append(i)
                    elif a.v in fn.build.closed and placeholder(a.t) and (len(self.closed) == 0 or self.closed[len(self.closed) - 1] is not i):
                        self.closed.append(i)
        self.follow: list[str] = []

    def rt(self, v: str) -> bool:
        return self.makers[v] == "rt"

    def open_left(self) -> bool:
        # does a placeholder remain: a value's that nothing the frontend decided reached, or an
        # operand's that reads a module global or a field decided after this function was built
        for v in self.types:
            if placeholder(self.types[v]):
                return True
        for i in self.closed:
            for a in i.a:
                if placeholder(a.t):
                    return True
        return False

    def unsettled(self, v: str) -> bool:
        # is v's type open where this settling may decide it: not, before Gen.instantiate, an rt
        # op's result whose type is still its signature's
        d = self.types[v]
        if v not in self.defs or not open_type(d, self.rt(v), self.classes):
            return False
        return self.late or placeholder(d) or not self.rt(v)

    def hole(self, i: Ins, d: str, tries: list[str]) -> None:
        # the type that a use gave the hole of op i (Gen.holes), which makes or reads a value of
        # type d, as the first of tries
        if i.k > 0 and i.k < len(self.holes):
            h = self.holes[i.k]
            if h != "" and same_kind(h, d) and h not in tries:
                tries.append(h)

    def define(self, v: str, t: str) -> None:
        # give v type t where it is defined, and the positions of its op that bind it so
        self.types[v] = t
        i = self.defs[v]
        if self.makers[v] == "slot":
            i.t = t if i.k == 2 else t[1:]
        else:
            i.t = t
            self.tie(i, -1, t)
        self.follow.append(v)

    def operand(self, i: Ins, j: int, t: str) -> None:
        # op i reads its operand j at type t, and the positions that bind it so take what t gives;
        # a value whose definition leaves a placeholder that t fills takes t too (a [None] list
        # stored into the slot that refine typed, a template's empty result: Gen.typed_empty)
        i.a[j] = retyped(i.a[j], t)
        self.tie(i, j, t)
        v = i.a[j].v
        if v in self.defs and self.types[v] != t and (placeholder(self.types[v]) or self.rt(v)) and open_type(self.types[v], self.rt(v), self.classes) and fills(self.types[v], t, self.rt(v), self.classes):
            self.define(v, t)  # (also an rt op's result that its signature still types: [None] * n)

    def tie(self, i: Ins, j: int, t: str) -> None:
        # The positions of op i that its row's types column binds by the variable that position j
        # binds (mem.load's &$T and $T), now that j has type t: each that leaves open what t
        # gives it takes that. An rt op's are its runtime signature's (tie_rt)
        if i.op == "rt":
            self.tie_rt(i)
            return
        p = tie_part(i, j)
        if len(p) == 0 or p[1] == "" or len(t) <= len(p[0]) + len(p[3]) or not t.startswith(p[0]) or not t.endswith(p[3]):
            return
        bound = t[len(p[0]) : len(t) - len(p[3])]
        for k in range(len(i.a)):
            q = tie_part(i, k)
            if k != j and len(q) > 0 and q[1] == p[1]:
                want = q[0] + bound + q[3]
                if i.a[k].t != want and open_type(i.a[k].t, i.op == "rt", self.classes) and fills(i.a[k].t, want, i.op == "rt", self.classes):
                    self.operand(i, k, want)
        q = tie_part(i, -1)
        if j >= 0 and len(q) > 0 and q[1] == p[1]:
            want = q[0] + bound + q[3]
            for n in i.r:
                v = tmpname(n)
                if v in self.defs and self.defs[v] is i and self.types[v] == i.t and i.t != want and open_type(i.t, i.op == "rt", self.classes) and fills(i.t, want, i.op == "rt", self.classes):
                    self.define(v, want)

    def tie_rt(self, i: Ins) -> None:
        # The variables of rt op i's runtime signature (RT_VARS), bound as Gen.instantiate binds
        # them (instantiate_op) by its result and its operands whose types leave nothing open,
        # the receiver's last (rt_bind), give each operand and the result whose type leaves open
        # what they make it that type (a [None] list's None, *opt[?], once the list is a
        # list[opt[str]]); one that still has the signature's own type is instantiate's
        if i.s not in self.rtfns or not self.rtfns[i.s].generic:
            return
        sig = self.rtfns[i.s].sig
        n = min(len(i.a), len(sig) - 1)
        bound: dict[str, str] = {}
        if i.t != sig[0] and not i.t.startswith("%") and not open_type(i.t, True, self.classes):
            rt_bind(sig[0], i.t, bound, False)
        for j in rt_operand_order(sig):
            if j <= n:
                u = i.a[j - 1].t
                if u != sig[j] and not u.startswith("%") and not open_type(u, True, self.classes):
                    rt_bind(sig[j], u, bound, False)
        for j in range(n):
            s = sig[j + 1]
            a = i.a[j]
            if not rt_generic(s) or rt_open(s, bound):
                continue
            want = rt_subst(s, bound)
            if a.t != want and open_type(a.t, True, self.classes) and fills(a.t, want, True, self.classes):
                self.operand(i, j, want)  # (also one its signature still types: S of list.mul)
        if len(i.r) > 0 and rt_generic(sig[0]) and not rt_open(sig[0], bound) and "?" in i.t:
            want = rt_subst(sig[0], bound)
            v = tmpname(i.r[0])
            if i.t != want and v in self.defs and fills(i.t, want, True, self.classes):
                self.define(v, want)


def settle_decide(self, s: Settling, v: str) -> str:
    # The one type that v's open type leaves to give it, or "" for none. A placeholder takes only
    # what the frontend decided: the type the use that decided an empty container's hole gave it
    # (Gen.holes), where that is the container's op or an empty.kind of a template's empty
    # result (Gen.typed_empty). A runtime type variable that Gen.instantiate bound to nothing
    # takes the type of the first operand that reads v at a type which leaves nothing open and
    # is more than a machine word, but a runtime signature's operand; each other such operand
    # must read it at that type or by a view (ircheck.value_view): the runtime reads a bytes as
    # a str
    d = s.types[v]
    rt = s.rt(v)
    tries: list[str] = []
    i = s.defs[v]
    if s.poly and placeholder(d):
        return ""
    if makes_hole(i):
        s.hole(i, d, tries)
    for r in s.readers.get(v, []):
        if r.op == "empty.kind":
            s.hole(r, d, tries)  # (what a template's call returns: Gen.typed_empty)
    if placeholder(d):
        for t in tries:
            if fills(d, t, rt, s.classes):
                return t
        return ""
    reads: list[str] = []
    by_rt: list[bool] = []
    for r in s.readers.get(v, []):
        for a in r.a:
            if a.v == v and not a.t.startswith("%") and not open_type(a.t, r.op == "rt", s.classes):
                reads.append(a.t)
                by_rt.append(r.op == "rt")
    for t in reads:
        if t not in tries:
            tries.append(t)
    for t in reads:
        if is_opt(t) and unopt(t) not in tries:
            tries.append(unopt(t))  # (an operand that reads it as opt[T]: optional's view)
    for t in tries:
        if not fills(d, t, rt, s.classes):
            continue
        ok = True
        for j in range(len(reads)):
            if reads[j] != t and value_view(self, t, reads[j], rt, by_rt[j]) == "":
                ok = False
                break
        if ok:
            return t
    return ""


def settle_run(self, s: Settling) -> None:
    # Give the open values the types the frontend decided, and those that flow from them along
    # their ops' ties: each slot or value that it typed with a placeholder the type it decided
    # for it (FnBuild.decided), each operand that reads a value whose type is no longer open at a
    # placeholder that value's type (a module global's, Gen.gtypes); then decide the open values
    # until none is left that a round can decide, each round after the operands that read the
    # values it gave types follow them
    decided = s.fn.build.decided
    for v in list(s.types):
        i = s.defs[v]
        if i.op == "field.addr" and placeholder(s.types[v]) and i.a[0].t in self.classes:
            # (a field that only None had been given where this function addressed it: the type
            # a later store gave it, Gen.refine_field)
            ci = self.classes[i.a[0].t]
            if i.k >= 0 and i.k < len(ci.fields) and not placeholder(ci.ftypes[ci.fields[i.k]]) and fills(s.types[v], "&" + ci.ftypes[ci.fields[i.k]], False, s.classes):
                s.define(v, "&" + ci.ftypes[ci.fields[i.k]])
        if v in decided and placeholder(s.types[v]):
            for x in [decided[v], unopt(decided[v])]:
                t = "&" + x if s.makers[v] == "slot" and s.defs[v].k != 2 else x
                if fills(s.types[v], t, s.rt(v), s.classes):
                    s.define(v, t)
                    break
        if i.op == "mem.load" and placeholder(s.types[v]) and len(i.a) == 1 and i.a[0].v in decided and i.a[0].v not in s.defs:
            # (a load from the cell of a variable that closures take, Gen.cells: a word the
            # runtime allocated, which is no slot whose type its loads would follow)
            for x in [decided[i.a[0].v], unopt(decided[i.a[0].v])]:
                if fills(s.types[v], x, False, s.classes):
                    s.operand(i, 0, "&" + x)
                    s.define(v, x)
                    break
    if len(s.closed) > 0:
        types: dict[str, str] = {}
        makers: dict[str, str] = {}
        value_definitions(s.fn, types, makers, False)
        for i in s.closed:
            for j in range(len(i.a)):
                a = i.a[j]
                t = types.get(a.v, "")
                if a.v.startswith("@g.") and a.v[3:] in self.gtypes:
                    t = "&" + self.gtypes[a.v[3:]]  # (a module global's, Gen.decide_global)
                if a.v not in s.defs and placeholder(a.t) and t != "" and t != a.t and fills(a.t, t, i.op == "rt", s.classes):
                    s.operand(i, j, t)
    pending: list[str] = []
    for v in s.types:
        if s.unsettled(v):
            pending.append(v)
    progress = True
    while progress:
        while len(s.follow) > 0:
            v = s.follow.pop()
            t = s.types[v]
            for r in s.readers.get(v, []):
                for j in range(len(r.a)):
                    a = r.a[j]
                    if a.v == v and a.t != t and open_type(a.t, r.op == "rt", s.classes) and fills(a.t, t, r.op == "rt", s.classes):
                        s.operand(r, j, t)
        progress = False
        rest: list[str] = []
        for v in pending:
            if not s.unsettled(v):
                continue
            t = settle_decide(self, s, v)
            if t == "" or t == s.types[v]:
                rest.append(v)  # (or a class's name that an rt op's variable spells)
            else:
                s.define(v, t)
                progress = True
        pending = rest


def words_cast(self, fn: IFn, words: dict[str, str]) -> None:
    # A bits cast for each type an operand reads an rt op's machine word at (words: each rt op's
    # result of %ptr or %slot, as RUNTIME gives it): the cast reads the word as that type, right
    # after the op, and the operands read the cast (gen_cast: lowering erases it). A runtime
    # signature's operand of a type variable reads the word itself, as the runtime does; a type
    # that no bits cast reads a word as is left to the verifier.
    casts: dict[str, dict[str, str]] = {}
    after: dict[str, list[Ins]] = {}
    for b in fn.blocks:
        for i in b.code:
            for j in range(len(i.a)):
                a = i.a[j]
                if a.v not in words:
                    continue
                d = words[a.v]
                u = a.t
                if u.startswith("%") or (i.op == "rt" and rt_generic(u)):
                    continue
                if not ((d == "%ptr" and (ref_type(u) or (u.startswith("&") and native_type(u[1:], self.classes)))) or (d == "%slot" and (u == "int" or (u.startswith("*") and native_type(u[1:], self.classes))))):
                    continue
                if a.v not in casts:
                    casts[a.v] = {}
                if u not in casts[a.v]:
                    c = Ins("cast", u, "bits")
                    c.a = [Val(a.v, d)]
                    self.n += 1
                    c.r = one_num(self.n)
                    fn.casts.append(self.n)
                    casts[a.v][u] = tmpname(self.n)
                    if a.v not in after:
                        after[a.v] = []
                    after[a.v].append(c)
                i.a[j] = retyped(a, u)
                i.a[j].v = casts[a.v][u]
    if len(after) == 0:
        return
    for lp in fn.loops:
        # (a loop record's values, as its operands read them: new Vals, as another op may hold these)
        if lp.stop.v in casts and lp.stop.t in casts[lp.stop.v]:
            lp.stop = Val(casts[lp.stop.v][lp.stop.t], lp.stop.t)
        for k in range(len(lp.seqs)):
            x = lp.seqs[k]
            if x.v in casts and x.t in casts[x.v]:
                lp.seqs[k] = Val(casts[x.v][x.t], x.t)
    for b in fn.blocks:
        code: list[Ins] = []
        for i in b.code:
            code.append(i)
            if len(i.r) > 0 and i.op == "rt" and tmpname(i.r[0]) in after:
                for c in after[tmpname(i.r[0])]:
                    c.line = i.line
                    code.append(c)
        b.code = code


def gen_settle(self, fn: IFn, late: bool) -> None:
    # Give each value of fn, once it is built, one type (docs/typed-ir.md#operation-reference), as an MLIR
    # value has one. A placeholder the frontend gave a value before a later use decided its type
    # (an empty container's list[?], Gen.hole; a [None] list's NONE_ITEM; a first None's NONEVAR)
    # takes the type that the frontend decided (Settling: the hole's, Gen.decide_hole, and the
    # slot's or value's, FnBuild.decided) and the values that flow from it take theirs; a
    # runtime type variable that Gen.instantiate bound to nothing takes the one type its uses
    # read it at; and, once instantiate has run (late), an rt op's machine word that an operand
    # reads as a typed value is read through a bits cast (words_cast). Before instantiate, the rt
    # ops' operands bind their variables to what is decided here: the values that empty
    # containers hold. Most functions hold neither, which one look at their ops' types (and
    # FnBuild.settle) tells
    open_ = False
    words: dict[str, str] = {}
    for i in fn.slots:
        if placeholder(i.t):
            open_ = True
    for b in fn.blocks:
        for i in b.code:
            if "?" in i.t:
                open_ = True
            elif late and i.op == "rt" and len(i.r) > 0:
                if i.t == "%ptr" or i.t == "%slot":
                    words[tmpname(i.r[0])] = i.t
                elif rt_generic(i.t):
                    open_ = True
    if fn.build.settle:
        # (the frontend decided a placeholder of fn's, which ops built before read; or fn reads a
        # first None's field or module global, whose type a later store may decide)
        open_ = True
    if open_:
        s = Settling(fn, self.holes, class_names(self), self.rtfns, late)
        settle_run(self, s)
        if late and s.open_left() and not fn.build.reopened:
            fn.build.reopened = True
            self.openfns.append(fn)  # (for what is decided once it is built: gen_settle_program)
    if len(words) > 0:
        words_cast(self, fn, words)


def gen_settle_program(self) -> None:
    # Once the whole program is built, give the functions that a placeholder was left in (Gen.openfns)
    # what the frontend decided after them: a module global's type (Gen.decide_global), a hole that
    # a template's later return decided (Gen.decide_hole), a field's that only None had been given
    # (Gen.refine_field)
    if len(self.openfns) == 0:
        return
    classes = class_names(self)
    for fn in self.openfns:
        settle_run(self, Settling(fn, self.holes, classes, self.rtfns, True))
    self.openfns = []


def instantiate_op(i: Ins, sig: list[str], types: dict[str, str], pending: dict[str, bool], lates: list[str]) -> bool:
    # Gen.instantiate of rt op i, whose runtime function's signature is sig, in a function whose
    # values have types, but those that pending holds, whose types are still their signatures':
    # its type variables bind to its result's type where its builder gave one (not the
    # signature's), then to its operands' (rt_bind): the others', then the receiver's, as the
    # verifier binds them (rt_instance_error). An operand's type is the one its builder gave it
    # where that is not the signature's (a list op's), else its value's, as a receiver's that of
    # the value an optional holds (a runtime function's receiver is never None). Each operand
    # and the result whose builder left them the signature's types get them with the variables
    # replaced (rt_subst), but an operand that reads a value that claims no type (%slot, %ptr)
    # has that type. The builder's result type binds first, so that no operand overrides it (the
    # verifier binds the result last, to check it). Returns whether it retyped the result; the
    # pending values its operands read go to lates.
    bound: dict[str, str] = {}
    n = min(len(i.a), len(sig) - 1)
    if i.t != sig[0]:
        rt_bind(sig[0], i.t, bound, False)
    found: list[str] = []
    for j in range(n):
        s = sig[j + 1]
        a = i.a[j]
        t = ""
        if rt_generic(s):
            if a.t != s:
                t = a.t
            elif a.v in pending:
                lates.append(a.v)
            elif a.v in types:
                t = unopt(types[a.v]) if s == "S" else types[a.v]
        found.append(t)
    for j in rt_operand_order(sig):
        if j <= n and found[j - 1] != "":
            rt_bind(sig[j], found[j - 1], bound, False)
    for j in range(n):
        s = sig[j + 1]
        a = i.a[j]
        if a.t != s or not rt_generic(s):
            continue
        t = rt_subst(s, bound)
        d = found[j]
        if (d == "%slot" and s.startswith("*")) or (d == "%ptr" and not s.startswith("*")):
            t = d
        if t != a.t:
            i.a[j] = Val(a.v, t)
    if i.t == sig[0] and rt_generic(sig[0]):
        t = rt_subst(sig[0], bound)
        if t != i.t:
            i.t = t
            return True
    return False


def gen_list_len(self, o: Val) -> str:
    # The semantic owner survives to the bounds pass; LLVM still emits one load.
    i = Ins("list.len", "int", "")
    i.a = [o]
    error = list_read_error(i)
    if error != "":
        fail(f"internal error: list.len: {error}", 0)
    self.put(i, 1)
    return tmpname(i.r[0])


def gen_list_get(self, key: str, args: list[Val]) -> str:
    # Preserve the concrete receiver and packed result independently of the ABI.
    i = Ins("rt", "*" + elem(args[0].t) if key == "list.get" and len(args) > 0 else "dyn", key)
    i.a = args
    error = list_read_error(i, self.rtfns[key].sig if key in self.rtfns else None)
    if error != "":
        fail(f"internal error: {key}: {error}", 0)
    name = rtsym(key)
    if self.rtmode and "@" + name == self.curfn.ll:
        self.err(f"{name}() implements an operation that it uses: write it without that operation")
    self.runtime(name)
    self.put(i, 1)
    return tmpname(i.r[0])


def gen_list_write(self, key: str, args: list[Val]) -> None:
    # Operands have already been evaluated and encoded by the caller, in Python
    # order. Preserve the original identity box alongside its packed payload.
    i = Ins("rt", "None", key)
    i.a = args
    error = list_write_error(i, int_lists(), self.rtfns[key].sig if key in self.rtfns else None)
    if error != "":
        fail(f"internal error: {key}: {error}", 0)
    name = rtsym(key)
    if self.rtmode and "@" + name == self.curfn.ll:
        self.err(f"{name}() implements an operation that it uses: write it without that operation")
    self.runtime(name)
    self.add(i)


def gen_alloc_fixed(self, t: str) -> Val:
    # A zeroed, GC-scanned class or fixed tuple: only lowering chooses its byte size, and the call
    # (lowering's alloc_call: pys_alloc, or with allocelide pys_new for an object that holds no
    # reference, which it declares; whether one does is known once the class's layout is final)
    if self.rtmode and self.curfn.ll == "@pys_alloc":
        self.err("pys_alloc() implements an operation that it uses: write it without that operation")
    self.runtime("pys_alloc")
    i = Ins("alloc.fixed", t, "")
    self.put(i, 1)
    return Val(tmpname(i.r[0]), t)

def gen_runtime(self, name: str) -> str:
    # declare runtime function name (its LLVM symbol) from its RUNTIME entry; its key
    if name not in RTSYM:
        fail(f"internal error: no RUNTIME entry for {name}", 0)
    k = RTSYM[name]
    if k not in self.rtfns:
        self.rtfns[k] = RtFn(k)
    return k

def gen_hole(self, kind: str) -> Ins:
    # a new list, dict or set (kind) whose type a later use decides: the op holds a new hole
    i = Ins("rt", "dict[?,?]" if kind == "dict" else f"{kind}[?]", f"{kind}.new")
    i.a = [Val("0", "int")]  # (a dict's key kind, a set's element kind: the hole's, when it is lowered)
    if kind == "dict":
        i.a.append(Val("0", "int"))
    i.k = len(self.holes)
    self.holes.append("")
    self.holeops.append(i)
    self.holefns.append(self.fn)
    self.runtime(f"pys_{kind}_new")
    self.put(i, 1)
    return i

def class_names(self) -> dict[str, bool]:
    # the names of the program's classes (Gen.classes), as fills and open_type take them
    classes: dict[str, bool] = {}
    for c in self.classes:
        classes[c] = True
    return classes


def gen_decide_global(self, name: str, t: str) -> None:
    # module global name holds a t from here on, which only an empty container or None had given
    # it: so does its declaration (Gen.globs), and Gen.settle gives the ops compiled before that
    # read or store it at the placeholder its type (Gen.gtypes)
    g = "@g." + name
    for v in self.globs:
        if v.v == g and placeholder(v.t) and fills(v.t, t, False, class_names(self)):
            v.t = t


def gen_decide_value(self, v: Val, t: str) -> None:
    # the frontend reads value v, which an op whose type leaves a placeholder open may define, as
    # a t (a conversion's, a typed location's, the list that list(()) makes): that is the type
    # it decided for v, which Gen.settle gives v where it is defined (FnBuild.decided), or t's T
    # where t is a T | None
    if v.v.startswith("%") and not placeholder(t):
        self.fn.build.decided[v.v] = t
        self.fn.build.settle = True


def gen_decide_hole(self, k: int, t: str, read: bool = True) -> None:
    # hole k holds a t (a list's, dict's or set's type) from here on: so does the result of the
    # op that makes its container (Gen.hole), at once, as no use reads it before its type is
    # decided but at the placeholder (its local's slot and the reads of it, a template's return:
    # Gen.settle gives those the type decided). read: a use may have read it so; a
    # comprehension's list has none before its items decide it
    self.undo_hole(k)
    self.holes[k] = t
    i = self.holeops[k]
    fn = self.holefns[k]
    if i is None or fn is None or i.op != "rt" or "?" not in i.t or not same_kind(i.t, t):
        return
    if placeholder(fn.f.ret) and fn is not self.fn:
        return  # (a template's empty result that it returns open: each call types it, Gen.typed_empty)
    i.t = t
    if read:
        fn.build.closed[tmpname(i.r[0])] = True
        self.reopen(fn)


def gen_reopen(self, fn: IFn) -> None:
    # the frontend decided a placeholder in fn's IR: Gen.settle gives the ops built before it that
    # read it the type decided, at fn's end, or once the program is built where fn is (openfns)
    fn.build.settle = True
    if fn is not self.fn and not fn.build.reopened:
        fn.build.reopened = True
        self.openfns.append(fn)

def gen_checked(self, op: str, a: str, b: str) -> list[str]:
    # [result, overflowed] of 64-bit a op b (op: + - *), from llvm.s<op>.with.overflow.i64
    self.runtime(f"llvm.{CHECKED[op]}.with.overflow.i64")
    i = Ins("ovf", "int", op)
    i.a = [Val(a, "int"), Val(b, "int")]
    self.put(i, 3)  # (the call's {i64, i1}, then the two extractvalues)
    return [tmpname(i.r[1]), tmpname(i.r[2])]

def gen_guard(self, bad: str, msg: str) -> None:
    # if bad, jump to a block (one per function and message) that raises msg ("Kind: text"); in a
    # try statement, one per function, message and landing block (whose key the check holds in x).
    # With line tables, one per line too, after a newline in the key, so that a traceback shows the
    # line that failed (Gen.function_body)
    key = msg if self.handler == "" else f"{self.handler} {msg}"
    if LISTSTUBS[0] and msg.startswith("NotImplementedError: "):
        STUBS[stub_key(self.line, msg[21:])] = True  # (check --stubs: gen_raise_)
    if self.source_lines.enabled:
        key = f"{key}\n{self.line}"
    if key not in self.fn.cold:
        self.fn.cold[key] = self.label()
        if self.handler != "":
            self.fn.coldh[key] = self.handler
    l = self.label()
    i = Ins("check", "", msg)
    if key != msg:
        i.x = key
    i.a = [Val(bad, "bool")]
    i.b = [l]
    self.add(i)
    self.term = True
    self.place(l)

def gen_primitive(self, name: str, vals: list[Val]) -> Val:
    # runtime.py's _rt.<name>(...): see RTL
    if name not in RTL:
        self.err(f"_rt.{name} is not a runtime primitive")
    if name == "call":
        # call(f, a, ...): an icall of the code at f with the ints, whose effects are any (Gen.opfx)
        if len(vals) < 1 or len(vals) > 9 or vals[0].t != RTPTR or any(v.t != "int" for v in vals[1:]):
            self.err(f"_rt.call() takes (_rt.Ptr, and up to eight ints), not ({', '.join(['_rt.Ptr' if v.t == RTPTR else typestr(v.t) for v in vals])})")
        c = Ins("icall", "int", "")
        c.a = list(vals)
        self.put(c, 1)
        return Val(tmpname(c.r[0]), "int")
    if name == "const":
        # const("name", w, ...): the words, int literals, of a constant of the module's own (Data
        # "const"), as runtime.c's static const I x[] = {...}: each function naming it shares them,
        # with the same words. Nothing writes them, so they are no state of the functions that read them
        lit = vals[0].v[5:] if len(vals) > 0 and vals[0].v.startswith("@rec.") else ""
        ok = lit != "" and not ("0" <= lit[0] and lit[0] <= "9") and len(vals) >= 2 and len(vals) <= 257
        for ch in lit:
            ok = ok and (ch == "_" or ("a" <= ch and ch <= "z") or ("A" <= ch and ch <= "Z") or ("0" <= ch and ch <= "9"))
        words: list[str] = []
        for v in vals[1:]:
            digits = v.v[1:] if v.v.startswith("-") else v.v
            ok = ok and v.t == "int" and digits.isdigit() and len(digits) <= 19 and (digits[0] != "0" or digits == "0")
            if ok and (int(v.v) > 9223372036854775807 or int(v.v) < -9223372036854775807 - 1):
                ok = False
            words.append(v.v)
        if not ok:
            self.err("_rt.const() takes the constant's name, an identifier, as a str literal, and its words, from 1 to 256 64-bit int literals")
        g = "@rt.const." + lit
        text = ", ".join(words)
        for sd in self.consts:
            if sd.kind == "const" and sd.name == g and sd.text != text:
                self.err(f"_rt.const(): '{lit}' has the words {sd.text} where another function names it")
        if not any(sd.kind == "const" and sd.name == g for sd in self.consts):
            sd = Data("const", g)
            sd.text = text
            self.consts.append(sd)
        return Val(g, RTPTR)
    sig = RTL[name].split(":")
    want = sig[0].split(",") if sig[0] != "" else []
    fits = len(want) == len(vals)
    for j in range(len(vals) if fits else 0):
        # (ref: any reference, which runtime.py reads as the layout it knows it to be)
        t = vals[j].t
        fits = fits and (t == want[j] or (want[j] == "ref" and lt(t) == "ptr" and not t.startswith("%") and not t.startswith("&") and not t.startswith("*") and t != "None"))
    if not fits:
        self.err(f"_rt.{name}() takes ({sig[0].replace(',', ', ').replace('ref', 'a reference').replace(RTPTR, '_rt.Ptr')}), not ({', '.join([typestr(v.t) for v in vals])})")
    a = [v.v for v in vals]
    if name == "static" or name == "fn":
        lit = a[0][5:] if a[0].startswith("@rec.") else ""
        if name == "fn":
            # fn(name): the address of runtime.py's exported function of that name, as C's &f, for C
            # code that calls it with its own signature (the unwinder calls an action as void (*)(void *))
            if lit not in self.rtdefs:
                self.err("_rt.fn() takes the name of a function that runtime.py defines and exports (pys_*), as a str literal")
            return Val(self.rtdefs[lit].ll, RTPTR)
        # static("name", n): n words of the module's own storage (Data "static"), zero at the start,
        # as runtime.c's static I x[n]: each function naming it shares them, with that count
        ok = lit != "" and not ("0" <= lit[0] and lit[0] <= "9")
        for ch in lit:
            ok = ok and (ch == "_" or ("a" <= ch and ch <= "z") or ("A" <= ch and ch <= "Z") or ("0" <= ch and ch <= "9"))
        nwords = int(a[1]) if a[1].isdigit() and len(a[1]) <= 6 else 0
        if not ok or nwords < 1 or nwords > 65536:
            self.err("_rt.static() takes the static's name, an identifier, as a str literal, and its count of words, from 1 to 65536, as an int literal")
        g = "@rt.static." + lit
        for sd in self.consts:
            if sd.kind == "static" and sd.name == g and sd.text != str(nwords):
                self.err(f"_rt.static(): '{lit}' is {sd.text} words where another function names it")
        if not any(sd.kind == "static" and sd.name == g for sd in self.consts):
            sd = Data("static", g)
            sd.text = str(nwords)
            self.consts.append(sd)
        return Val(g, RTPTR)
    if name in ("nil", "ptr", "addr", "ref", "as_str", "word", "put", "byte_at", "put_byte", "i32_at", "put_i32", "at", "offset",
                "get", "set", "getp", "setp", "field", "sizeof", "move", "cpy", "fill", "cmp", "local", "words"):
        return machine_primitive(self, name, vals)
    # (a str's length and bytes are tagged, and the length bounded, in runtime.py's module, which
    # defines the metadata: lib/_pystachy_bytearray.py's module has the same operations untagged)
    lenr = "length.range" if self.rtmode else ""
    lenw = "length" if self.rtmode else ""
    data = "bytes" if self.rtmode else ""
    if name == "wrap_add" or name == "wrap_sub" or name == "wrap_mul":
        return Val(self.scalar(name[5:], [Val(a[0], 'int'), Val(a[1], 'int')]), "int")
    if name == "udiv" or name == "urem":
        self.guard(self.num_cmp('==', Val(a[1], "int"), Val('0', "int")).v, "ZeroDivisionError: integer division or modulo by zero")
        return Val(self.scalar(name, [Val(a[0], 'int'), Val(a[1], 'int')]), "int")
    if name == "sdiv" or name == "srem":
        signed_divisor = vals[1]
        zero = self.num_cmp("==", signed_divisor, Val("0", "int"))
        self.guard(zero.v, "ZeroDivisionError: integer modulo by zero" if name == "srem" else "ZeroDivisionError: integer division or modulo by zero")
        neg_one = self.num_cmp("==", signed_divisor, Val("-1", "int"))
        if name == "sdiv":
            minimum = self.num_cmp("==", vals[0], Val("-9223372036854775808", "int"))
            self.guard(self.scalar("and", [minimum, neg_one]), "OverflowError: integer result does not fit in 64 bits")
        else:
            # LLVM srem is undefined for MIN / -1. Both 1 and -1 divide every input exactly.
            signed_divisor = Val(self.select(neg_one.v, Val("1", "int"), signed_divisor), "int")
        return Val(self.scalar(name, [vals[0], signed_divisor]), "int")
    if name == "ctlz":
        return Val(self.rt("llvm.ctlz.i64", "i64", [f"i64 {a[0]}", "i1 false"]), "int")
    if name == "ctpop":
        return Val(self.rt("llvm.ctpop.i64", "i64", [f"i64 {a[0]}"]), "int")
    if name == "mul_ovf":
        return Val(self.checked("*", a[0], a[1])[1], "bool")
    if name == "mul_hi":
        # the product in 128 bits, where it cannot wrap; LLVM makes it one widening multiply
        p = self.scalar('mul', [Val(self.scalar_cast('zext', Val(a[0], 'int'), '%i128'), '%i128'), Val(self.scalar_cast('zext', Val(a[1], 'int'), '%i128'), '%i128')])
        return Val(self.scalar_cast('trunc', Val(self.scalar('lshr', [Val(p, '%i128'), Val('64', '%i128')]), '%i128'), 'int'), "int")
    if name == "urem_wide" or name == "udiv_wide":
        # Divide the unsigned 128-bit hi:lo by d, returning the low word of the result.
        self.guard(self.num_cmp("==", vals[2], Val("0", "int")).v, "ZeroDivisionError: integer division or modulo by zero")
        hi = Val(self.scalar_cast("zext", vals[0], "%i128"), "%i128")
        shifted_hi = Val(self.scalar("shl", [hi, Val("64", "%i128")]), "%i128")
        lo = Val(self.scalar_cast("zext", vals[1], "%i128"), "%i128")
        dividend = Val(self.scalar("or", [shifted_hi, lo]), "%i128")
        divisor = Val(self.scalar_cast("zext", vals[2], "%i128"), "%i128")
        wide = Val(self.scalar(name[:4], [dividend, divisor]), "%i128")
        return Val(self.scalar_cast("trunc", wide, "int"), "int")
    if name == "float_bits":
        return Val(self.scalar_cast('bitcast', Val(a[0], 'float'), 'int'), "int")
    if name == "bits_float":
        return Val(self.scalar_cast('bitcast', Val(a[0], 'int'), 'float'), "float")
    if name == "fma":
        return Val(self.rt("llvm.fma.f64", "double", [f"double {a[0]}", f"double {a[1]}", f"double {a[2]}"]), "float")
    if name == "sqrt":
        return Val(self.rt("llvm.sqrt.f64", "double", [f"double {a[0]}"]), "float")
    if name == "fdiv":
        return Val(self.scalar('fdiv', [Val(a[0], 'float'), Val(a[1], 'float')]), "float")
    if name == "ftrunc":
        return Val(self.rt("llvm.trunc.f64", "double", [f"double {a[0]}"]), "float")
    if name == "ffloor":
        return Val(self.rt("llvm.floor.f64", "double", [f"double {a[0]}"]), "float")
    if name == "fceil":
        return Val(self.rt("llvm.ceil.f64", "double", [f"double {a[0]}"]), "float")
    if name == "frint":
        return Val(self.rt("llvm.nearbyint.f64", "double", [f"double {a[0]}"]), "float")
    if name == "copysign":
        return Val(self.rt("llvm.copysign.f64", "double", [f"double {a[0]}", f"double {a[1]}"]), "float")
    if name == "f2i":
        return Val(self.scalar_cast("fptosi", vals[0], "int"), "int")
    if name == "ult" or name == "ule":
        return self.int_ucmp("<" if name == "ult" else "<=", vals[0], vals[1])
    if name == "shl" or name == "lshr" or name == "ashr":
        # by n mod 64, as the hardware shifts (LLVM would make a larger shift poison)
        return Val(self.scalar(name, [Val(a[0], 'int'), Val(self.scalar('and', [Val(a[1], 'int'), Val('63', 'int')]), 'int')]), "int")
    if name == "str_done":
        return vals[0]
    if name == "null":
        return Val(self.scalar_cmp('eq', Val(a[0], '%ptr'), Val('null', '%ptr')), "bool")
    if name == "same":
        # same(a, i, b, j, n): within both, and n >= 0
        n0 = self.mload('int', a[0], lenr)
        n1 = self.mload('int', a[2], lenr)
        for p, lhs, rhs in [("<", a[4], "0"), (">", a[1], n0), (">", a[4], self.scalar('sub', [Val(n0, 'int'), Val(a[1], 'int')])),
                            (">", a[3], n1), (">", a[4], self.scalar('sub', [Val(n1, 'int'), Val(a[3], 'int')]))]:
            x = self.num_cmp(p, Val(lhs, "int"), Val(rhs, "int")) if p == "<" else self.int_ucmp(p, Val(lhs, "int"), Val(rhs, "int"))
            self.guard(x.v, "IndexError: compare out of range")
        p0 = self.maddr('%byte', a[0], f"{self.scalar('add', [Val(a[1], 'int'), Val(str(STR_HEADER_SIZE), 'int')])}")
        p1 = self.maddr('%byte', a[2], f"{self.scalar('add', [Val(a[3], 'int'), Val(str(STR_HEADER_SIZE), 'int')])}")
        return Val(self.scalar_cmp('eq', Val(self.rt('memcmp', 'i32', [f'ptr {p0}', f'ptr {p1}', f'i64 {a[4]}']), '%i32'), Val('0', '%i32')), "bool")
    if name == "find_byte":
        # find_byte(s, c, st, en): 0 <= st <= en <= len(s)
        n0 = self.mload('int', a[0], lenr)
        for lhs, rhs in [(a[3], n0), (a[2], a[3])]:
            self.guard(self.int_ucmp(">", Val(lhs, "int"), Val(rhs, "int")).v, "IndexError: search out of range")
        self.guard(self.int_ucmp('>', Val(a[1], "int"), Val('255', "int")).v, "ValueError: byte must be in range(0, 256)")
        p0 = self.maddr('%byte', a[0], f"{self.scalar('add', [Val(a[2], 'int'), Val(str(STR_HEADER_SIZE), 'int')])}")
        f = self.rt("memchr", "ptr", [f"ptr {p0}", f"i32 {self.scalar_cast('trunc', Val(a[1], 'int'), '%i32')}", f"i64 {self.scalar('sub', [Val(a[3], 'int'), Val(a[2], 'int')])}"])
        d = self.scalar('sub', [Val(self.scalar_cast('ptrtoint', Val(f, '%ptr'), 'int'), 'int'), Val(self.scalar_cast('ptrtoint', Val(a[0], '%ptr'), 'int'), 'int')])
        return Val(self.select(self.scalar_cmp('eq', Val(f, '%ptr'), Val('null', '%ptr')), Val('-1', 'int'), Val(self.scalar('sub', [Val(d, 'int'), Val(str(STR_HEADER_SIZE), 'int')]), 'int')), "int")
    if name == "find_sub":
        # find_sub(h, n, st, en): 0 <= st <= en <= len(h)
        n0 = self.mload('int', a[0], lenr)
        for lhs, rhs in [(a[3], n0), (a[2], a[3])]:
            self.guard(self.int_ucmp(">", Val(lhs, "int"), Val(rhs, "int")).v, "IndexError: search out of range")
        p0 = self.maddr('%byte', a[0], f"{self.scalar('add', [Val(a[2], 'int'), Val(str(STR_HEADER_SIZE), 'int')])}")
        p1 = self.maddr('%byte', a[1], str(STR_HEADER_SIZE))
        m = self.mload('int', a[1], lenr)
        f = self.rt("memmem", "ptr", [f"ptr {p0}", f"i64 {self.scalar('sub', [Val(a[3], 'int'), Val(a[2], 'int')])}", f"ptr {p1}", f"i64 {m}"])
        d = self.scalar('sub', [Val(self.scalar_cast('ptrtoint', Val(f, '%ptr'), 'int'), 'int'), Val(self.scalar_cast('ptrtoint', Val(a[0], '%ptr'), 'int'), 'int')])
        return Val(self.select(self.scalar_cmp('eq', Val(f, '%ptr'), Val('null', '%ptr')), Val('-1', 'int'), Val(self.scalar('sub', [Val(d, 'int'), Val(str(STR_HEADER_SIZE), 'int')]), 'int')), "int")
    if name == "fail":
        if not a[0].startswith("@s."):
            self.err("_rt.fail() takes the exception's name as a str literal")
        self.raise_(self.strvals[int(a[0][3:])], a[1])
        self.place(self.label())  # (not reached)
        return Val("null", "None")
    if name == "str_new":
        # a size the allocator cannot serve (negative, or past 2**63 with the header and NUL)
        # is CPython's MemoryError, as in runtime.c
        self.guard(self.int_ucmp('>', Val(a[0], "int"), Val(str(9223372036854775807 - STR_HEADER_SIZE - 1), "int")).v, "MemoryError: ")
        r = self.rt("pys_alloc_atomic", "ptr", [f"i64 {self.scalar('add', [Val(a[0], 'int'), Val(str(STR_HEADER_SIZE + 1), 'int')], 'nuw nsw')}"])  # zeroed: dict_hash, chars1 and NUL
        self.mstore('int', a[0], r, lenw)
        return Val(r, "str")
    # the others index a str: an unsigned compare with its length also rejects a negative index
    n = self.mload('int', a[0], lenr)
    if name == "copy":
        # copy(dst, at, src, lo, n): dst[at:at + n] = src[lo:lo + n], within both
        m = self.mload('int', a[2], lenr)
        for p, lhs, rhs in [("<", a[4], "0"), (">", a[1], n), (">", a[4], self.scalar('sub', [Val(n, 'int'), Val(a[1], 'int')])),
                            (">", a[3], m), (">", a[4], self.scalar('sub', [Val(m, 'int'), Val(a[3], 'int')]))]:
            x = self.num_cmp(p, Val(lhs, "int"), Val(rhs, "int")) if p == "<" else self.int_ucmp(p, Val(lhs, "int"), Val(rhs, "int"))
            self.guard(x.v, "IndexError: copy out of range")
        dst = self.maddr('%byte', a[0], f"{self.scalar('add', [Val(a[1], 'int'), Val(str(STR_HEADER_SIZE), 'int')])}")
        src = self.maddr('%byte', a[2], f"{self.scalar('add', [Val(a[3], 'int'), Val(str(STR_HEADER_SIZE), 'int')])}")
        self.rt("llvm.memmove.p0.p0.i64", "void", [f"ptr {dst}", f"ptr {src}", f"i64 {a[4]}", "i1 false"])
        return Val("null", "None")
    self.guard(self.int_ucmp('>=', Val(a[1], "int"), Val(n, "int")).v, "IndexError: string index out of range")
    p = self.maddr('%byte', a[0], f"{self.scalar('add', [Val(a[1], 'int'), Val(str(STR_HEADER_SIZE), 'int')])}")
    if name == "byte":
        return Val(self.scalar_cast('zext', Val(self.mload('%byte', p, data), '%byte'), 'int'), "int")
    self.guard(self.int_ucmp('>', Val(a[2], "int"), Val('255', "int")).v, "ValueError: byte must be in range(0, 256)")
    self.mstore('%byte', f"{self.scalar_cast('trunc', Val(a[2], 'int'), '%byte')}", p, data)
    return Val("null", "None")

def machine_primitive(self, name: str, vals: list[Val]) -> Val:
    # runtime.py's machine memory (_rt.word, _rt.get, ...): loads, stores and addresses that
    # nothing checks, as runtime.c's are not. An address is a %ptr to the IR, which reads any
    # reference; a value that runtime.py keeps is an rtptr (_rt.Ptr)
    a = [v.v for v in vals]
    none = Val("null", "None")
    if name == "nil":
        return Val("null", RTPTR)
    if name == "ptr":
        return self.cast(Val(self.scalar_cast("inttoptr", vals[0], "%ptr"), "%ptr"), RTPTR, "bits")
    if name == "addr":
        return Val(self.scalar_cast("ptrtoint", Val(a[0], "%ptr"), "int"), "int")
    if name == "ref" or name == "as_str":
        t = RTPTR if name == "ref" else "str"
        return vals[0] if vals[0].t == t else self.cast(vals[0], t, "raw")
    if name == "word":
        return Val(self.mload("int", self.maddr("int", a[0], a[1]), "rt.word"), "int")
    if name == "put":
        self.mstore("int", a[2], self.maddr("int", a[0], a[1]), "rt.word")
        return none
    if name == "byte_at":
        return Val(self.scalar_cast("zext", Val(self.mload("%byte", self.maddr("%byte", a[0], a[1])), "%byte"), "int"), "int")
    if name == "put_byte":
        self.mstore("%byte", self.scalar_cast("trunc", vals[2], "%byte"), self.maddr("%byte", a[0], a[1]))
        return none
    if name == "i32_at":
        return Val(self.scalar_cast("sext", Val(self.mload("%i32", self.maddr("%i32", a[0], a[1])), "%i32"), "int"), "int")
    if name == "put_i32":
        self.mstore("%i32", self.scalar_cast("trunc", vals[2], "%i32"), self.maddr("%i32", a[0], a[1]))
        return none
    if name == "at" or name == "offset":
        return self.cast(Val(self.maddr("int" if name == "at" else "%byte", a[0], a[1]), "%ptr"), RTPTR, "bits")
    if name == "move":
        self.rt("llvm.memmove.p0.p0.i64", "void", [f"ptr {a[0]}", f"ptr {a[1]}", f"i64 {a[2]}", "i1 false"])
        return none
    if name == "cpy":
        self.rt("llvm.memcpy.p0.p0.i64", "void", [f"ptr {a[0]}", f"ptr {a[1]}", f"i64 {a[2]}", "i1 false"])
        return none
    if name == "fill":
        self.rt("llvm.memset.p0.i64", "void", [f"ptr {a[0]}", f"i8 {self.scalar_cast('trunc', vals[1], '%byte')}", f"i64 {a[2]}", "i1 false"])
        return none
    if name == "cmp":
        return Val(self.scalar_cast("sext", Val(self.rt("memcmp", "i32", [f"ptr {a[0]}", f"ptr {a[1]}", f"i64 {a[2]}"]), "%i32"), "int"), "int")
    if name == "local" or name == "words":
        # storage in this function's frame, as runtime.c's local struct (Buf b) or array (I w[2]):
        # n words that the function's entry block allocates, a stack tuple's (lowered to an alloca
        # of [n x i64]), its contents unset. Its address may go to the functions this one calls,
        # and the collector's scan of the native stack reads its words as it reads C's locals.
        # A record's fields are words or pointers, so n words hold one on any target
        n = 0
        if name == "words":
            n = int(a[0]) if a[0].isdigit() else 0
            if n < 1 or n > 256:
                self.err("_rt.words() takes the count of words, from 1 to 256, as an int literal")
        else:
            if not a[0].startswith("@rec.") or a[0][5:] not in RTRECORDS:
                self.err("_rt.local() takes a record of the runtime (RTRECORDS) as a str literal")
            n = len(RTRECORDS[a[0][5:]].split())
        t = self.ctype("tuple", ["int"] * n)
        self.n += 1
        i = Ins("slot", t, "")
        i.k = 2
        i.r = one_num(self.n)
        self.slot(i)
        return self.cast(Val(f"%stk.{self.n}", t), RTPTR, "raw")
    # the others name a record of runtime.c's, or one of its fields, by a literal
    lit = a[0] if name == "sizeof" else a[1]
    if not lit.startswith("@rec."):
        self.err(f"_rt.{name}() takes {'the record' if name == 'sizeof' else 'the field, as Record.field,'} as a str literal")
    spec = lit[5:]  # (Gen.builtin's, which evaluates no constant for it)
    if name == "sizeof":
        if spec not in RTRECORDS:
            self.err(f"_rt.sizeof(): '{spec}' is no record of the runtime (RTRECORDS)")
        end = self.maddr("rec." + spec, "null", str(len(RTRECORDS[spec].split())))
        return Val(self.scalar_cast("ptrtoint", Val(end, "%ptr"), "int"), "int")
    f = rt_field(spec)
    if len(f) == 0:
        self.err(f"_rt.{name}(): '{spec}' is no field of a record of the runtime (RTRECORDS)")
    if name != "field" and (f[2] == "ptr") != (name == "getp" or name == "setp"):
        self.err(f"_rt.{name}(): {spec} holds {'an address: read it with _rt.getp and write it with _rt.setp' if f[2] == 'ptr' else 'a word: read it with _rt.get and write it with _rt.set'}")
    p = self.maddr("rec." + f[0], a[0], f[1], True)
    if name == "field":
        return self.cast(Val(p, "%ptr"), RTPTR, "bits")
    # (a str's length has the tag that its other reads and writes give it)
    tag = "length" if spec == "Str.len" else "rt.int" if f[2] == "int" else "rt.ptr"
    if name == "get":
        return Val(self.mload("int", p, tag), "int")
    if name == "getp":
        return self.cast(Val(self.mload("%ptr", p, tag), "%ptr"), RTPTR, "bits")
    self.mstore("int" if name == "set" else "%ptr", a[2], p, tag)
    return none

def gen_iop(self, op: str, a: str, b: str) -> str:
    # checked 64-bit arithmetic (op: + - *): overflow raises OverflowError (CPython would grow the int)
    if self.rtmode and self.curfn.unchecked:
        # (runtime mode's @_rt.unchecked: as runtime.c's signed arithmetic on sizes and indexes,
        # whose overflow is undefined, so that LLVM knows of a size what it knows there)
        return self.scalar("add" if op == "+" else "sub" if op == "-" else "mul", [Val(a, "int"), Val(b, "int")], "nsw")
    r = self.checked(op, a, b)
    self.guard(r[1], "OverflowError: integer result does not fit in 64 bits")
    return r[0]

def gen_notnone(self, v: Val, msg: str) -> None:
    # objects may be None (null); using one that is raises like CPython
    if v.t in self.classes and v.v not in self.nn:
        self.guard(self.ptr_cmp('==', v, Val('null', 'None')).v, msg)

def gen_unwrap(self, v: Val, msg: str) -> Val:
    # an optional value used where only the type it holds works: None raises msg ("Kind: text")
    if not is_opt(v.t):
        return v
    if STRICT[0]:
        NONEUSES[stub_key(self.line, msg)] = True  # (check --strict: driver.strict_diags)
    self.guard(self.ptr_cmp('==', v, Val('null', 'None')).v, msg)
    return self.deref(v)

def gen_deref(self, v: Val) -> Val:
    # an optional value known not to be None, as the value it holds: the same pointer, or an
    # int's, float's or bool's box read (a promoting int's two words: bigints.py)
    if not is_sopt(v.t):
        return Val(v.v, unopt(v.t)).identity(v)
    if v.t == BIGOPT:
        return self.big_unbox(v)
    return self.from_word(self.mload('int', v.v), unopt(v.t)).identity(v)

def gen_reboxes(self, a: str, b: str) -> bool:
    # is tuple type a tuple type b, but for items that are ints, floats or bools where b's may
    # be None (boxed), items that one of them holds as Any values (boxed, or unboxed with
    # dyn_unbox's check: dynamic.py), and that are as they are otherwise
    if not is_tuple(a) or not is_tuple(b) or len(targs(a)) != len(targs(b)) or a == b:
        return False
    for i in range(len(targs(a))):
        x = targs(a)[i]
        y = targs(b)[i]
        if x == "int+" and y != "int+":
            x = "int"  # (coerce narrows a promoting int item first, as 64-bit storage takes it: bigints.py)
        dyn = x != y and ((y == "dyn" and self.dyn_boxable(x) == "") or (x == "dyn" and self.dyn_boxable(y) == ""))
        big = y == "int+" and x == "int"  # (a promoting int holds it, bigints.py; the other way, coerce tests)
        fs = x == EMPTYFS and is_fset(unopt(y))  # (frozenset() that nothing typed: an empty one of y's, coerce)
        fs = fs or (x == "frozenset[dyn]" and x != y and is_fset(unopt(y)) and self.fset_unboxes(selem(unopt(y))))  # (one of Any values: a checked copy, coerce)
        if not self.widens(x, y) and not (is_sopt(y) and x == unopt(y)) and not self.uboxes(x, y) and not self.reboxes(x, y) and not self.vtuple_fits(x, y) and not dyn and not big and not fs:
            return False
    return True

def gen_convert_at(self, v: Val, t: str, label: str) -> Val:
    # v as a t, computed at the end of block label (before its terminator), where it reaches a
    # phi from: an int boxed as an int | None, an int | None known not to be None unboxed, or a
    # promoting int narrowed (bigints.py), whose test branches: convedge is then the block the
    # value reaches the phi from (label where no code does)
    self.convedge = label
    if not self.converts(v.t, t) and not narrows(v.t, t):
        return self.coerce(v, t)  # (no code)
    for b in self.fn.blocks:
        if b.label == label:
            return self.convert_in(v, t, b)
    if self.drying > 0:
        # (the block dry() began in is its own, in no list: its code is dropped, and only the
        # type is read)
        return Val(v.v, t)
    fail(f"internal error: no block {label} to convert {v.t} to {t} in", 0)
    return v

def gen_converts(self, a: str, b: str) -> bool:
    # does a value of type a take code to be one of type b (convert_in): also a runtime-length
    # tuple whose items each become a box (coerce's pys_vtuple_box), which a join of tuples makes;
    # and an object as a value of an interface, its box (interfaces.py)
    return self.boxes(a, b) or (is_sopt(a) and b == unopt(a)) or (b == "int+" and a == "int") or (is_vtuple(a) and is_vtuple(unopt(b)) and is_sopt(targs(unopt(b))[0]) and targs(a)[0] == unopt(targs(unopt(b))[0])) or (self.is_iface(b) and a != b and a != "None" and not self.is_iface(a) and self.iface_impl(a) == "")

def gen_boxes(self, a: str, b: str) -> bool:
    # is a value of type a one of type b once boxed: an int as an int | None, a member as a
    # union, also as tuple items, and a value as a dynamic one (dynamic.py); and a fixed tuple
    # as a runtime-length one, a new tuple of its items (vtuple_fits)
    if b == "dyn":
        return a != "dyn" and self.dyn_boxable(a) == ""
    return (is_sopt(b) and a == unopt(b)) or (b == BIGOPT and a == "int") or self.uboxes(a, b) or self.reboxes(a, b) or self.vtuple_fits(a, b)

def gen_vtuple_fits(self, a: str, b: str) -> bool:
    # is fixed tuple type a one of runtime-length tuple type b (or b | None) once its items are
    # copied into a new tuple (coerce's vtuple_make): items of b's item type, or that are one
    # as they are or boxed; the empty tuple's too
    if not is_tuple(a) or not is_vtuple(unopt(b)):
        return False
    et = targs(unopt(b))[0]
    return all(x == et or self.widens(x, et) or self.boxes(x, et) for x in targs(a))

def gen_convert_in(self, v: Val, t: str, blk: Blk) -> Val:
    # v as a t, at the end of block blk, which has ended (see convert_at): a test the conversion
    # makes branches, and its end, convedge, is a block of its own, which takes blk's terminator
    here = self.blk
    cur = self.cur
    term = self.term
    handler = self.handler
    self.blk = blk
    last = blk.code.pop()
    self.cur = blk.label
    self.term = False
    self.handler = blk.handler  # (a test's raise goes where one in blk would)
    r = self.deref(v) if is_sopt(v.t) and t == unopt(v.t) else self.coerce(v, t)
    self.blk.code.append(last)
    self.convedge = self.cur
    self.blk = here
    self.cur = cur
    self.term = term
    self.handler = handler
    return r

def gen_sconst(self, s: str) -> str:
    if s in self.strs:
        return self.strs[s]
    name = f"@s.{len(self.strs)}"
    self.strs[s] = name
    self.strvals.append(s)
    d = Data("string", name)
    d.text = s
    self.consts.append(d)
    return name

def gen_bconst(self, s: str) -> str:
    # a bytes constant of s (a character per byte): a Str as a str constant is (sconst), but
    # named apart, so that no str folding takes its text and a str of the same bytes is another
    # object
    if s in self.bstrs:
        return self.bstrs[s]
    name = f"@b.{len(self.bstrs)}"
    self.bstrs[s] = name
    d = Data("string", name)
    d.text = s
    self.consts.append(d)
    return name

def gen_alloca(self, t: str, name: str) -> str:
    if t == "None":
        self.err(f"cannot infer the type of '{name}' from None; annotate it ({name}: T | None = None)")
    if t == "":
        self.err(f"cannot infer the type of '{name}'; add a type annotation")
    if name != "" and name in self.cells and name not in self.compvars:
        # a variable a closure takes: its cell, which the function allocated as it began (an int
        # of a module whose ints promote is a promoting int there, which a nonlocal write may
        # need: bigints.py)
        if t == "int" and self.int_policy(self.line):
            t = "int+"
        self.ltype[name] = t
        self.lreg[name] = self.cells[name]
        self.anyopt = self.anyopt or is_opt(t) or is_union(t) or t == "dyn" or t in self.classes
        if name in self.fn.build.delflags:
            self.lflag[name] = self.fn.build.delflags[name]  # (in the cell: a generator reads it too)
        elif name in self.uflags:
            self.n += 1
            self.lflag[name] = f"%{name}.def.{self.n}"
            i = Ins("slot", "bool", name)
            i.k = 1
            i.r = one_num(self.n)
            self.slot(i)
        return self.cells[name]
    self.n += 1
    r = f"%{name or 'h'}.{self.n}"
    self.anyopt = self.anyopt or is_opt(t) or is_union(t) or t == "dyn" or t in self.classes
    i = Ins("slot", t, name)
    i.r = one_num(self.n)
    self.slot(i)
    if name != "" and name in self.compvars:
        self.fn.unkept[r] = True  # (its binding ends with its comprehension: keep_bindings)
    if name != "":
        self.ltype[name] = t
        self.lreg[name] = r
        if name in self.uflags and name not in self.compvars:
            # "is assigned" flag for a local that some read may find unassigned
            self.lflag[name] = f"%{name}.def.{self.n}"
            i = Ins("slot", "bool", name)
            i.k = 1
            i.r = one_num(self.n)
            self.slot(i)
        if t == "str" and name in self.appends and name not in self.owned and name not in self.compvars:
            # the owned flag of a str local that the function appends to (str_append): one for
            # the name, which its later slots share, as every read and store of it clears the flag
            i = Ins("slot", "int", name + ".own")
            i.r = one_num(self.n)
            self.slot(i)
            self.owned[name] = f"%{name}.own.{self.n}"
        self.idbox.pop(name, "")
        if numeric_identity(t) and self.idhere() and (not self.fn.build.numeric_only or name in self.curfn.idnames):
            # the box of its binding as an Any value (idbox): null, as each slot is where the
            # function begins, until a store or its first crossing gives it one (dyn_box)
            i = Ins("slot", "dyn", name + ".box")
            i.r = one_num(self.n)
            self.slot(i)
            self.idbox[name] = f"%{name}.box.{self.n}"
            # Local generations distinguish an emitted store from one that actually runs.
            # This stack-only counter is dead when the value never needs identity.
            i = Ins("slot", "int", name + ".boxgen")
            i.r = one_num(self.n)
            self.slot(i)
    return r

# ---- value conversions
