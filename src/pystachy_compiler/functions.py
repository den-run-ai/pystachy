"""Functions component of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.analysis import del_targets, except_targets, globals_in, lambda_flags, local_names, nonlocal_decls, numeric_lists, numeric_statement, numeric_return_names, stale_contexts, str_appends, targets
from src.pystachy_compiler.diagnostics import NORETURNS, STRICT, Rejoin, int_program, stub_key
from src.pystachy_compiler.ir import IFn, Ins, Try, Val, share_operands
from src.pystachy_compiler.symbols import FnInfo
from src.pystachy_compiler.local_versions import local_versions
from src.pystachy_compiler.names import short
from src.pystachy_compiler.optimizations import recursion_unsnapshot
from src.pystachy_compiler.specs import BIG, CTYPES, NONEVAR, RTPTR, RTSYM, STALE
from src.pystachy_compiler.syntax import Node, mk, put_kid, put_kids
from src.pystachy_compiler.variables import inferred_container_signature
from src.pystachy_compiler.utils import (
    two_words,
    cell_boxes,
    cell_flag_word,
    RtFn,
    clone,
    closure_default_slots,
    identity_abi,
    is_list,
    is_opt,
    lt,
    numeric_identity,
    rename,
    rt_subset,
    takes_self,
    typestr,
)


def gen_enter(self, f: FnInfo, body: list[Node]) -> None:
    # the code generator's state at the start of function f, whose statements are body
    inferred_container_signature(self, f)
    self.fn = IFn(f)
    self.fn.located = True  # (each op it adds takes the line being compiled: Gen.add)
    self.blk = self.fn.blocks[0]
    self.ltype = {}
    self.lreg = {}
    self.gdecl = {}
    self.assigned = {}
    self.compvars = {}
    self.loops = []
    self.exits = []
    self.wdepth = []
    self.handler = ""
    self.excs = []
    self.shadows = []
    self.n = 0
    self.cur = "entry"
    self.term = False
    self.ret = f.ret
    self.retann = f.node.kind == "def" and f.node.kids[1].kind != "noann"
    self.nn = {}
    self.dynints = {}
    self.dyntested = {}
    self.selfname = ""
    self.uflags = f.uflags
    self.lflag = {}
    self.iflag = {}
    self.appends = {}
    self.owned = {}
    self.idbox = {}
    self.idstores = {}
    self.lcs = []
    self.lct = []
    self.lcsoft = []
    self.nonevars = {}
    self.nonesites = {}
    self.nonepending = {}
    self.narrowed = {}
    self.preadn = []
    self.preadv = []
    self.preads = []
    self.preadb = []
    self.pdoms = {}
    self.psess = [0]
    self.pfield = ""
    self.lkk = {}
    self.branch = 0
    self.cells = {}
    self.nlw = {}
    # (none of the operation that was compiling when this function's compile began: see Frame)
    self.drying = 0
    self.carried = Val("", "")
    self.nonecmp = False
    self.fieldcmp = False
    self.rolex = ""
    self.cmpnode = self.nokey
    self.stkkey = self.nokey
    self.reflcopies = 1
    self.stmtexpr = None
    self.dmemo = []
    self.curfn = f
    self.line = f.node.line
    if not self.modlevel:
        local_names(body, self.assigned)
        globals_in(body, self.gdecl)  # (global holds for the whole function, also from a dead branch)
    if not self.rtmode and not f.gen:
        # The depth this function was entered at, which its handlers restore (callees that
        # raised may have left it higher), before any local handler or body code. Capture
        # it before dry() can build temporary landings: their discarded blocks must not
        # leave a live token referring to a discarded definition. A source function or lambda
        # (not a module's code, nor a Callable's adapter or a shared virtual dispatch, which
        # forward to one) may count as a frame: Gen.recursionscope decides once the program
        # is built, and makes this op its checked entry (docs/internals.md#native-recursion-depth).
        self.fn.counted = f.node.kind == "def" and len(f.node.kids) >= 3 and f.name != "<callable>" and f.name != "<dispatch>"
        self.fn.rdepth = self.rt("pys_recursion_depth", "i64", [])

def gen_materialize(self, f: FnInfo) -> None:
    # Flow annotates nodes and cls substitution renames them: each compiled inherited
    # method needs its own body, but an unused one retains only its declaration header.
    if not f.pending:
        return
    f.pending = False
    self.materialized.append(f)  # (a back-out makes it pending again, as its body's writes are undone: tried_back)
    put_kid(f.node, 2, clone(f.orig.kids[2]))
    c = f.cls
    if c in self.classes and self.classes[c].origin in self.classes:
        # (a specialization's: its template's name, as in the methods declared from the
        # template's own defs, whose cls(...) makes the specialization that fits the arguments)
        c = self.classes[c].origin
    rename(f.node.kids[2], f.orig.kids[0].kids[0].s, c)
    mod = self.flowmod
    self.flowmod = f.mod
    ctx = self.flowctx[f.mod]
    self.flow_function(f, ctx[0], ctx[1], ctx[2])
    self.flowmod = mod

def gen_function(self, f: FnInfo, body: list[Node]) -> None:
    if f.pending:
        self.materialize(f)
        body = f.node.kids[2].kids
    declnode = f.node  # (its declaration's, which a back-out gives back: tried_back)
    if not self.modlevel and not self.rtmode and len(f.node.kids) >= 3:
        versioned = local_versions(f, body)
        # Template instances share their declaration. Mark this instance's
        # eligible stores without changing another instance's AST.
        if len(versioned) > 0:
            body = versioned
            # (a copy of the declaration whose block holds versioned, already copies: not
            # another copy of the statements it replaces)
            block = f.node.kids[2]
            kept = block.kids
            put_kids(block, [])
            f.node = clone(f.node)
            put_kids(block, kept)
            put_kids(f.node.kids[2], body)
    if f.cls != "" and self.classes[f.cls].bad != "":
        self.err(self.classes[f.cls].bad)
    if f.bad != "" and not f.generic:
        self.err(f.bad)
    self.compiled_fns.append(f)
    self.compiled_ret.append(f.ret)
    self.compiled_noret.append(f.noret)
    self.compiled_node.append(declnode)
    self.compiled_scalar.append(f.scalar_args)
    self.compiled_only.append(f.scalar_only)
    self.compiled[f.ll] = True
    self.building[f.ll] = True
    sel = self.selfcls
    self.selfcls = ""  # (its annotations name its class's types: f.cls's, see tvar)
    tried = self.xtry  # (an attempt this function's narrowing makes lasts to its end: narrows)
    ret = f.ret
    noret = f.noret
    asked = self.dyn_asked(f)
    start = self.tried()
    replayed: list[str] = []
    while True:
        again: list[str] = []
        try:
            self.function_body(f, body)
            self.join_reads(replayed)
            self.joins_settled(replayed)  # (read again: the joins it found since may be compiled again with)
            replayed = []
            # (not where the body asked to be compiled again with dynamic storage: dyn_again
            # comes first, as the program's next pass compiles it so, and joins wait for it)
            again = self.joins_again(f, start, None) if self.dyn_asked(f) == asked else []
            if len(again) == 0:
                break
        except Rejoin as retry:
            # (an optional attempt in its body failed: the body again, with that attempt declined
            # from where its compile started, see redeclined, or its error asked for narrowings
            # (wanted_at); not a module's code, whose declarations and global stores nothing
            # takes back: the program's next pass instead; or the body found joins whose first
            # reads it made, which an error after them may have ended: the body again with them,
            # see joins_again)
            if f.name == "<module>" or not (self.redeclined(start, retry) or self.wanted_at(start, retry)):
                again = self.joins_again(f, start, retry) if self.dyn_asked(f) == asked else []
                if len(again) == 0:
                    self.join_span(f, start)
                    raise
        if len(again) > 0:
            replayed = again
        self.building[f.ll] = True
        self.compiled[f.ll] = True
        self.selfcls = ""
        f.ret = ret
        f.noret = noret
        start = self.tried()
    while self.dyn_again(f, asked):
        # (an Any value reached storage that its first value typed, in a module that compiles
        # Any so: again, with that storage dynamic from the start, see dyn_widen)
        f.ret = "dyn" if f.ll in self.dynrets else ret
        f.noret = noret
        asked = self.dyn_asked(f)
        self.function_body(f, body)
    self.join_span(f, start)
    self.multirun_frame(f)  # (its parameters, locals and result: Gen.multirun_of)
    del self.building[f.ll]
    self.selfcls = sel
    self.xtry = tried
    self.number_casts()  # (after its last value: gen_cast)
    self.settle(self.fn, False)  # (the values of empty containers, which instantiate reads)
    self.instantiate(self.fn)
    self.settle(self.fn, True)  # (what instantiate left open, and the runtime's words)
    share_operands(self.fn)  # (its IR is complete: what its ops read stays until lowering)
    self.fn.n = self.n
    self.fn.build.otherbinds = None  # the binding index is needed only while building this function
    self.fns.append(self.fn)

def gen_numeric_proof(self, f: FnInfo, body: list[Node]) -> None:
    was = (1 if f.scalar_only else 0) + (2 if f.scalar_args else 0)
    gen_numeric_flags(self, f, body)
    if (1 if f.scalar_only else 0) + (2 if f.scalar_args else 0) != was:
        # (a call's proof of another function, which a back-out gives back: tried_back)
        self.scalog_f.append(f)
        self.scalog_old.append(was)


def gen_numeric_flags(self, f: FnInfo, body: list[Node]) -> None:
    f.scalar_only = False
    f.scalar_args = False
    f.idnames = {}
    scalar_none = f.ret == "None" or (f.infer and f.ret == "")
    scalar_return = not f.infer and f.ret in ["int", "float", "bool"] and f.node.kind == "def" and len(f.node.kids) == 3 and all(p.kids[0].kind != "noann" for p in f.node.kids[0].kids)
    # A method's receiver (own: numeric_value) may read its plain fields; its numeric
    # parameters' proof is the same. The receiver itself is no numeric name.
    first = 1 if takes_self(f) and len(f.ptypes) > 0 and f.ptypes[0] in self.classes and not f.generic else 0
    if not self.rtmode and identity_abi(f) and (scalar_none or scalar_return or (not f.infer and numeric_identity(f.ret))) and f.node.kind == "def" and len(f.node.kids) == 3 and f.clo < 0 and not f.gen and f.vararg < 0 and f.kwarg < 0 and all(t in ["int", "float", "bool", "list[int]", "list[float]"] for t in f.ptypes[first:]):
        names: dict[str, bool] = {}
        local_names(body, names)
        own: dict[str, str] = {}
        if first == 1:
            if f.params[0] in names:
                return
            own = self.receiver_fields(f.ptypes[0], f.params[0], body, names)
        # Reading a concrete numeric global cannot expose an argument's identity.
        # Global writes and callbacks remain outside numeric_statement's proof, and
        # a returned global still snapshots its own box through the normal read path.
        # (Only the globals that a node of the body spells: the proof asks names for nothing
        # else, and a call's proof of its callee would otherwise copy every global each time.)
        spelled: dict[str, bool] = {}
        pending = list(body)
        while len(pending) > 0:
            node = pending.pop()
            spelled[node.s] = True
            pending.extend(node.kids)
        for global_name in spelled:
            if global_name in self.gtypes and self.gtypes[global_name] in ["int", "float", "bool"]:
                names[global_name] = True
        lists: list[str] = []
        for j in range(first, len(f.params)):
            if f.ptypes[j].startswith("list["):
                # (a list parameter: its items are read as numbers, never stored to)
                own["[" + f.params[j]] = "param"
                lists.append(f.params[j])
                names.pop(f.params[j], False)
            else:
                names[f.params[j]] = True
        numeric_lists(body, f.params, names, own)
        for x in own:
            if x.startswith("["):
                lists.append(x[1:])
        blocked: dict[str, bool] = {}
        for nm in ["int", "float", "bool", "range", "print", "len"]:
            if nm in self.mvars or nm in self.gtypes or nm in self.funcs or nm in self.classes or nm in self.aliases or nm in self.fglobals:
                blocked[nm] = True
        # This belongs to the fresh IFn, so dynamic widening/restarts recompute it and
        # nested function compilation saves/restores it with the existing Frame.
        f.scalar_only = (scalar_none or scalar_return) and all(numeric_statement(n, names, blocked, own, scalar_none) for n in body)
        f.scalar_args = f.scalar_only or all(numeric_statement(n, names, blocked, own, scalar_none, True) for n in body)
        if len(lists) > 0 and not scalar_none and (f.scalar_only or f.scalar_args):
            # (a list's item may be the object the function returns: the proof fails, as no box
            # of it is kept; an item read only as a number, or a loop's variable that is never
            # returned, keeps none)
            gone = numeric_return_names(body)
            loops: dict[str, bool] = {}
            list_loop_names(body, lists, loops)
            if "[]" in gone or any(x in gone for x in loops):
                f.scalar_only = False
                f.scalar_args = False
    if f.scalar_args and not scalar_none:
        f.idnames = numeric_return_names(body)


def list_loop_names(body: list[Node], lists: list[str], out: dict[str, bool]) -> None:
    # the names that loops over the lists named lists bind, for x in xs (gen_numeric_flags)
    pending = list(body)
    while len(pending) > 0:
        st = pending.pop()
        if st.kind == "for" and st.kids[0].kind == "name" and st.kids[1].kind == "name" and st.kids[1].s in lists:
            out[st.kids[0].s] = True
        if st.kind != "def" and st.kind != "lambda" and st.kind != "class" and st.kind != "subclass":
            pending.extend(st.kids)


def gen_receiver_fields(self, c: str, me: str, body: list[Node], names: dict[str, bool]) -> dict[str, str]:
    # numeric_value's own for a method of class c whose receiver is me: me ("@"), the plain
    # fields of c (class_field: "." + field, its type), and the locals that body binds only to
    # one of me's bytes or str fields, x = me.f ("#" + x, which leave names)
    own: dict[str, str] = {"@": me}
    for fld in self.classes[c].ftypes:
        t = self.class_field(c, fld)
        if t != "":
            own["." + fld] = t
    seqs: dict[str, str] = {}
    other: dict[str, bool] = {}
    pending = [x for x in body]
    while len(pending) > 0:
        st = pending.pop()
        if st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[1].kind == "attr" and len(st.kids[1].kids) == 1 and st.kids[1].kids[0].kind == "name" and st.kids[1].kids[0].s == me and own.get("." + st.kids[1].s, "") in ["bytes", "str"]:
            x = st.kids[0].s
            t = own["." + st.kids[1].s]
            if seqs.get(x, t) != t:
                other[x] = True
            seqs[x] = t
        else:
            targets(st, other, True)
        if st.kind != "def" and st.kind != "lambda" and st.kind != "class" and st.kind != "subclass":
            pending.extend(st.kids)
    for x in seqs:
        if x not in other and x != me:
            own["#" + x] = seqs[x]
            names.pop(x, False)
    return own


def gen_function_body(self, f: FnInfo, body: list[Node]) -> None:
    # one compilation of f's code into a new IFn (gen_function)
    self.enter(f, body)
    # (the joins of f's own locals, its return and its locals first assigned None: read from
    # here, as local_hint and none_resolve read them without logging each one, see hint)
    own = self.fnkey(f)
    self.hint_mark(own + "|")
    self.hint_mark("none:" + own + "|")
    if f.infer and f.ret == "" and self.hint_has(own + "|return"):
        f.ret = self.hint(own + "|return")  # (a join's type: as if annotated, see join_hint)
        self.ret = f.ret
    self.numeric_proof(f, body)
    self.fn.build.numeric_only = f.scalar_only
    if takes_self(f) and not f.nullable_self:
        # Attribute calls check the receiver; explicit C.m(o, ...) may pass None and
        # uses its own specialization without these assumptions (including self loads).
        self.nn["%a0"] = True
        if f.params[0] not in self.assigned:
            self.selfname = f.params[0]
    if not self.modlevel:
        # the variables that the defs and lambdas in it take: each lives in a cell, which the
        # closures share with it (see closure). Opt-in cells reserve a second word
        # for a numeric binding's box: every closure and nonlocal writer shares it.
        # Like runtime.c's gc_box, request 15 for the 16-byte scanned slot. Only the
        # base and second-word addresses escape; no one-past-cell pointer is made.
        # A promoting value can also enter a template in a non-promoting module.
        # If any module opts in, reserve two words for every captured payload:
        # 15 and 23 for 16- and 24-byte cells, with the box in the third word.
        # The closures size it alike, whatever this function's calling convention
        # (cell_boxes: an exported function's cells hold boxes too, #2279).
        big = int_program()
        boxed = cell_boxes()
        # (a variable that a del or the end of an except clause unbinds and that a stored
        # generator expression reads late keeps its "is bound" flag in its cell too, after its
        # value and box, which the generator's reads test: FnBuild.delflags)
        dels: dict[str, bool] = {}
        for st in body:
            del_targets(st, dels)
            except_targets(st, dels)
        late = self.genexp_late(f, body) if len(dels) > 0 else []
        for cv in self.cellvars(f, body):
            flagged = cv in dels and cv in late
            size = f"i64 {8 * (cell_flag_word() + 1) - 1}" if flagged else ("i64 23" if big else "i64 15") if boxed else ("i64 15" if big else "i64 8")
            self.cells[cv] = self.rt("pys_alloc", "ptr", [size])
            if boxed and self.fn_identity(f):
                # Define the address before any branch or loop can first bind the cell.
                self.idbox[cv] = self.cast(Val(self.maddr('int', self.cells[cv], '2' if big else '1', True), "%ptr"), "&dyn", "bits").v
            if flagged:
                flag = self.cast(Val(self.maddr('int', self.cells[cv], str(cell_flag_word()), True), "%ptr"), "&bool", "bits").v
                self.mem_store(Val(flag, "&bool"), Val("false", "bool"))
                self.fn.build.delflags[cv] = flag
        lf: dict[str, bool] = {}
        for st in body if f.clo < 0 or self.closures[f.clo].name != "<lambda>" else []:
            lambda_flags(st, False, lf)
        for nm in lf:
            # (the flag of a name its import binds that a lambda in it reads: a cell, which the
            # lambda's env holds too, see imp_flag)
            self.iflag[nm] = self.rt("pys_alloc", "ptr", ["i64 8"])
        if len(self.cells) > 0:
            nl: dict[str, bool] = {}
            for st in body:
                nonlocal_decls(st, nl)
            for cv in self.genexp_cells(f, body):
                nl[cv] = True  # (a generator expression's closure assigns it: genexp_value)
            for cv in self.cells:
                if cv in nl:
                    self.nlw[cv] = True
        if not self.rtmode:
            str_appends(body, self.appends)  # (those that are str locals get an owned flag: alloca)
    for i in range(len(f.params)):
        t = f.ptypes[i]
        if t == "None":
            # an argument that is None: the parameter is not passed, and reads of it are None
            self.nonevars[f.params[i]] = 0
            continue
        self.fn.ps.append(i)
        if self.dyn_widened(f.params[i]):
            # (one that an Any value is assigned later: a dynamic slot from the start, dyn_widen)
            incoming = Val(f"%a{i}", t)
            if identity_abi(f) and (t == "int" or t == "float"):
                # (null where the caller passed a new number: dyn_id_arg)
                incoming.idfrom = self.rt("pys_dyn_int_box" if t == "int" else "pys_dyn_float_box", "ptr", [f"{'i64' if t == 'int' else 'double'} %a{i}", f"ptr %aid{i}"])
            elif identity_abi(f) and t == BIG:
                slot = self.alloca("dyn", "")
                self.mem_store(Val(slot, "&dyn"), Val(f"%aid{i}", "dyn"))
                incoming.idslot = slot
                incoming.idheld = f"%aid{i}"
                incoming.idexact = True
            elif identity_abi(f) and numeric_identity(t):
                # (null where the caller passed a new number, dyn_id_arg: its object is made
                # here, as a new number's is)
                given = Val(f"%aid{i}", "dyn")
                given_at = self.cur
                make = self.label()
                done = self.label()
                self.cbr(self.ptr_cmp("==", given, Val("null", "dyn")).v, make, done)
                self.place(make)
                made = self.dyn_box(Val(f"%a{i}", t))
                made_at = self.cur
                self.br(done)
                self.place(done)
                ph = Ins("phi", "dyn", "")
                self.incoming(ph, given.v, given_at)
                self.incoming(ph, made.v, made_at)
                incoming.idfrom = self.phi(ph)
            self.mem_store(Val(self.alloca("dyn", f.params[i]), "&dyn"), self.dyn_box(incoming))
        elif f.cmprebind != "" and i == 1:
            self.mem_store(Val(self.alloca(f.cmprebind, f.params[i]), "&" + f.cmprebind), self.coerce(Val(f"%a{i}", t), f.cmprebind))
        elif t == NONEVAR:
            # A provisional argument is null-only until its producer's inference restarts.
            # The parameter's later stores can independently reveal its own payload type.
            pt = self.hint(f"none:{self.fnkey(f)}|{f.params[i]}", t)
            self.mem_store(Val(self.alloca(pt, f.params[i]), "&" + pt), self.coerce(Val("null", "None"), pt))
        else:
            # (as its slot's type: the cell of an int a closure takes holds a promoting int in a
            # module whose ints promote, gen_alloca)
            slot = self.alloca(t, f.params[i])
            held = self.ltype[f.params[i]]
            self.mem_store(Val(slot, "&" + held), self.coerce(Val(f"%a{i}", t), held))
        if identity_abi(f) and numeric_identity(t) and f.params[i] in self.idbox:
            self.mem_store(Val(self.idbox[f.params[i]], "&dyn"), Val(f"%aid{i}", "dyn"))
        if f.params[i] in self.lflag:
            self.mem_store(Val(self.lflag[f.params[i]], "&bool"), Val("true", "bool"))  # (a parameter that del unbinds)
    if f.clo >= 0:
        # a closure: the variables it takes are the cells its env holds
        c = self.closures[f.clo]
        for cv in c.nlw:
            self.nlw[cv] = True
        env = self.mem_load(Val(self.lreg['.env'], "&env")).v
        for i in range(len(c.caps)):
            if c.ctypes[i] == "None":
                self.nonevars[c.caps[i]] = 0  # (a parameter whose argument is None: it reads as None)
                continue
            a = self.maddr('int', env, f'{i}', True)
            # (its env's word holds the address of the variable's cell)
            if c.caps[i] in c.dflags:
                # (and the cell the address of its "is bound" flag, which each read tests:
                # FnBuild.delflags, Gen.read)
                w = self.mload('%ptr', a)
                self.lreg[c.caps[i]] = self.cast(Val(w, "%ptr"), "&" + c.ctypes[i], "bits").v
                self.fn.build.delflags[c.caps[i]] = self.cast(Val(self.maddr('int', w, str(cell_flag_word()), True), "%ptr"), "&bool", "bits").v
            else:
                self.lreg[c.caps[i]] = self.cast(Val(self.mload('%ptr', a), "%ptr"), "&" + c.ctypes[i], "bits").v
            self.ltype[c.caps[i]] = c.ctypes[i]
            if c.caps[i] not in c.nlw and c.caps[i] not in c.resumed:
                # (only the function that owns it stores the cell, and that one does not run
                # during a call this one makes: a call keeps the narrowing of a test here, as the
                # typed-IR check's proofs then do, IFn.ownedcells)
                self.fn.ownedcells.append(i)
            if numeric_identity(c.ctypes[i]) and cell_boxes() and self.fn_identity(f):
                self.idbox[c.caps[i]] = self.cast(Val(self.maddr('int', self.lreg[c.caps[i]], '2' if int_program() else '1', True), "%ptr"), "&dyn", "bits").v
        for j in range(len(c.iflags)):
            a = self.maddr('int', env, f'{len(c.caps) + closure_default_slots(c) + j}', True)
            self.iflag[c.iflags[j]] = self.cast(Val(self.mload('%ptr', a), "%ptr"), "&bool", "bits").v
        for cv in c.rebound:
            # (what a test of a variable its owner may bind again narrows holds until code may
            # run that lets the owner do so: the closure's yield, or a call that may resume the
            # owner's generator; not a stored generator expression's variable that it reads once,
            # into a slot of its own, below)
            if cv in self.lreg and cv not in c.once:
                if f.gen:
                    self.fn.build.cellyield[cv] = True
                if cv in c.resumed:
                    self.fn.build.cellcall[cv] = True
        for cv in sorted(c.seed):
            # (a stored generator expression's variable that a test narrowed where the expression
            # is written: its function may have bound it again since, so the test is stale from
            # the start, and a read tests it again or takes the variable's own type, cell_stale)
            if cv in self.fn.build.cellyield:
                self.narrowed = dict(self.narrowed)
                self.narrowed[STALE + cv] = c.seed[cv]
        if len(self.fn.build.cellyield) > 0 or len(self.fn.build.cellcall) > 0:
            voidable: dict[str, bool] = {}
            for cv in self.fn.build.cellyield:
                voidable[cv] = True
            for cv in self.fn.build.cellcall:
                voidable[cv] = True
            stale_contexts(body, voidable, self.fn.build.stalenodes, self.fn.build.stalemodes)
    self.none_ends()
    if f.gen:
        self.gen_begin(f)  # (a generator: a call makes it, and runs none of the code below)
        if f.clo >= 0:
            for cv in sorted(self.closures[f.clo].once):
                # (a stored generator expression's parameter of the function around it, which
                # that function has bound for the last time: read here, as the generator starts,
                # into a slot of its own, which its tests narrow as they do a local's)
                if cv in self.lreg:
                    t = self.ltype[cv]
                    box = self.idbox.get(cv, "")
                    v = self.mem_load(Val(self.lreg[cv], "&" + t))
                    self.mem_store(Val(self.alloca(t, cv), "&" + t), v)
                    if box != "":
                        # (its number as an Any value stays the one object that the function
                        # and its other closures see: the box beside the cell, not the slot's)
                        self.idbox[cv] = box
    if f.ll.startswith("@init."):
        # a module's code runs once, when the first import of it runs (its done flag: $, which no
        # module name holds, keeps it apart from the initializer of a submodule named done)
        done = f.ll + "$done"
        self.global_var(done, "bool")
        l1 = self.label()
        l2 = self.label()
        self.cbr(self.mem_load(Val(done, "&bool")).v, l1, l2)
        self.place(l1)
        self.ret_(Val("null", "None"))
        self.place(l2)
        self.mem_store(Val(done, "&bool"), Val("true", "bool"))
        # A retry after a failed initialization creates a fresh module in CPython. Its import
        # aliases start unbound too, even if the failed attempt had reached their imports.
        flags: dict[str, bool] = {}
        pending = [n for n in body]
        while len(pending) > 0:
            n = pending.pop()
            if n.kind == "bound":
                for imported_name in n.s.split():
                    flags[imported_name] = True
            elif n.kind != "def" and n.kind != "lambda":
                pending.extend(n.kids)
        for imported_name in flags:
            self.mem_store(Val(self.imp_flag(imported_name, True), "&bool"), Val("false", "bool"))
    hm = ""
    mark = Val("", "")
    slot = ""
    if f.ll.startswith("@init.") and self.eh:
        # an exception that leaves a module's code leaves the module not imported, as CPython
        # removes it from sys.modules: a landing block around the code clears its done flag
        # and throws again, so that a later import runs the code again
        mark = Val(self.rt("pys_try_mark", "i64", []), "int")
        slot = self.alloca("exc", "")
        hm = self.label()
        tr = Try(self.label())
        tr.landing = hm
        self.fn.tries.append(tr)
        self.handler = hm
        self.place(tr.body)
    self.lazy_fields(f, body)
    self.stmts(body)
    if f.ll.startswith("@init.") and f.ll[6:] in self.endread and not self.term:
        # (where its code ends, CPython's import attaches a submodule to its package: Gen.modchk)
        self.mem_store(Val(self.ended_flag(f.ll[6:]), "&bool"), Val("true", "bool"))
    if f.gen:
        self.gen_end(f)
    if f.ret == "":
        f.ret = "None"  # a template's function without a return statement that has a value
        f.noret = f.infer and self.term
        for b in self.fn.blocks:
            for x in b.code:
                f.noret = f.noret and x.op != "ret" and x.op != "ret.none"
    if f.infer:
        # its returns of None, before it was known what it returns: None for an object, and
        # str, list, dict or tuple T make it return T | None (ret.none is lowered from f.ret)
        for b in self.fn.blocks:
            for x in b.code:
                if x.op == "ret.none":
                    if f.ret != "None" and self.optional(f.ret) == "":
                        self.err(self.nonemix(f, f.ret))
                    if f.ret != self.optional(f.ret) and f.ret != "None":
                        self.reopt(self.optional(f.ret))
    if hm != "":
        if not self.term:
            self.ret_(Val("null", "None"))
        self.handler = ""
        e = self.landing(hm, slot, mark)
        self.mem_store(Val(f"{f.ll}$done", "&bool"), Val("false", "bool"))
        self.throw(e)
    if not self.term and f.ret == "dyn":
        self.ret_(Val(self.rtdata("pys_dyn_none_box"), "dyn"))  # (None, as a dynamic value: dynamic.py)
    if not self.term:
        if f.ret == "None" or (f.infer and f.ret in self.classes) or is_opt(f.ret) or (self.retann and f.ret != "" and self.optional(f.ret) == f.ret and self.ann_none(f.node.kids[1], [])):
            # (a template's function that ends without a return, or one returning T | None: None;
            # also C | None for a class C, whose type, C's, includes None without showing it)
            self.ret_(Val("null", f.ret))
        else:
            if STRICT[0]:
                NORETURNS[stub_key(f.node.line, short(f.name))] = True  # (check --strict: driver.strict_diags)
            self.raise_("RuntimeError", self.sconst(f"{short(f.name)}() ended without returning a value"))
    # One raise block serves every check of its message (guard). With line tables, one serves the
    # checks of a line, whose line it has (its key's last line); never the line of the statement the
    # function happens to end with
    ended = self.line
    for key in self.fn.cold:
        self.place(self.fn.cold[key])
        msg = key
        if key in self.fn.coldh:
            self.blk.handler = self.fn.coldh[key]
            msg = key[len(self.fn.coldh[key]) + 1 :]
        at = msg.find("\n")
        if at >= 0:
            self.line = int(msg[at + 1 :])
            msg = msg[:at]
        i = msg.find(": ")
        self.raise_(msg[:i], self.sconst(msg[i + 2 :]))
    self.line = ended
    if f.export:
        # the runtime's ABI: what runtime.c's prototype says, and what programs call: RUNTIME's
        # types, for an operation the compiler lowers to it
        for t in f.ptypes + [f.ret]:
            if t == "bool" or t == "":
                self.err(f"runtime function {f.name}() takes or returns {typestr(t) if t != '' else 'an untyped value'}: the runtime ABI passes bools as int")
        have = ["{i64, ptr}" if two_words(f, self.rtmode) else lt(f.ret)] + [lt(f.ptypes[j]) for j in self.fn.ps]
        if f.ll[1:] in RTSYM and have != RtFn(RTSYM[f.ll[1:]]).ll:
            want = RtFn(RTSYM[f.ll[1:]]).ll
            self.err(f"{f.name}() is defined as {have[0]}({', '.join(have[1:])}), but the compiler calls it as {want[0]}({', '.join(want[1:])}) (RUNTIME's {RTSYM[f.ll[1:]]})")
        ts = [f.ret] + [f.ptypes[j] for j in self.fn.ps]
        if f.ll[1:] in RTSYM and rt_subset(RTSYM[f.ll[1:]], ts) != "":
            # (the same LLVM types, but another layout: a tuple of two strs for one of three)
            self.err(f"{f.name}() is defined as {typestr(ts[0])}({', '.join([typestr(t) for t in ts[1:]])}), but the compiler calls it as {rt_subset(RTSYM[f.ll[1:]], ts)} (RUNTIME's {RTSYM[f.ll[1:]]})")
        self.untold(f, ts, "defined")
    if self.fn.rdepth != "" and not self.fn.counted and not self.fn.landed:
        # No handler restores the snapshot: do not charge module initializers or adapters
        # a load (a source function keeps it until Gen.recursionscope decides).
        recursion_unsnapshot(self.fn)

def gen_extern_args(self, x: Node, more: bool) -> list[str]:
    # decorator x, @ffi.extern(lib, symbol=""): the library and the symbol ("" for the function's
    # own name), its arguments bound as CPython binds the twin's (by position or keyword, with its
    # TypeError for what that signature does not take), each a string literal with no NUL in it.
    # more: the def has another decorator too, or is async (an error, as a bare @extern is)
    bad = '@extern takes the library ("" for the process\'s own) and an optional symbol name, as string literals'
    if len(x.kids) == 0 or more:
        self.err(bad)
    names = ["lib", "symbol"]
    given: dict[str, Node] = {}
    npos = 0
    for a in x.kids[0].kids[1:]:
        if a.kind == "starred" or a.kind == "dstar":
            self.err(bad)
        if a.kind != "kw":
            if npos < 2:
                given[names[npos]] = a
            npos += 1
        elif a.s not in names:
            self.err(f"extern() got an unexpected keyword argument '{a.s}'")
        elif a.s in given:
            self.err(f"extern() got multiple values for argument '{a.s}'")
        else:
            given[a.s] = a.kids[0]
    if npos > 2:
        self.err(f"extern() takes from 1 to 2 positional arguments but {npos} were given")
    if "lib" not in given:
        self.err("extern() missing 1 required positional argument: 'lib'")
    r: list[str] = []
    for k in names:
        v = given.get(k, mk("str", "", x.line, []))
        if v.kind != "str":
            self.err(bad)
        if chr(0) in v.s:
            # (the C string would end there: ctypes raises ValueError for the library's, and looks the
            # symbol up only as far as it, where the program surely meant the whole name)
            why = "ctypes raises ValueError: embedded null byte" if k == "lib" else "C would look up only the name before it"
            self.err(f"@extern's {'library' if k == 'lib' else 'symbol'} has a NUL character in it: {why}")
        r.append(v.s)
    return r

def gen_externtype(self, a: Node, t: str, what: str, f: FnInfo) -> str:
    # an @extern signature's type: "float", "c_float", "str", "bytes", their optional results, "None" or a CTYPES name, or a list
    # taken as its items, "list[float]" (double *) or "list[c_int64]" (int64_t *): the 8-byte slots
    # of runtime.c's List hold a float's bits and an int as they are, so C sees them in place
    ref = self.imported_ref(a)
    c = ref[4:] if ref.startswith("ffi.") else ""
    if c in CTYPES or c == "c_float" or (c == "c_buf" and what == "takes"):
        return c
    if what == "takes" and is_list(t) and a.kind == "index" and a.kids[1].kind in ("name", "attr"):
        ref = self.imported_ref(a.kids[1])
        e = a.kids[1].s if a.kids[1].kind == "name" else ref
        ce = ref[4:] if ref.startswith("ffi.") else ""
        if ce == "c_int64" or ce == "c_ssize_t":
            return "list[c_int64]"
        if t == "list[float]" and ce == "":  # (not list[c_float], also a list[float] to the subset: C would read floats)
            return "list[float]"
        if e == "int":
            self.err(f"C function {f.name}() takes list[int]: say which C integer type its items are (list[ffi.c_int64], which C gets as an int64_t *)")
        if ce in CTYPES or ce == "c_float":
            self.err(f"C function {f.name}() takes list[{e}]: C gets a list's items in place, 8 bytes each, as a double * (list[float]) or an int64_t * (list[ffi.c_int64]); copy them into the C type with a shim")
    if t == "int":
        self.err(f"C function {f.name}() {what} int: say which C integer type (ffi.c_int, c_uint, c_int64, c_uint64, c_size_t, c_ssize_t or c_void_p)")
    if t in ("float", "str", "bytes", "opt[bytes]") or (what == "returns" and t in ("None", "opt[str]")):
        return t
    self.err(f"C function {f.name}() {what} {typestr(t)}: an @extern function {'takes a C integer type, float, str, list[float] or list[ffi.c_int64]' if what == 'takes' else 'returns a C integer type, float or str, str | None or None'}")
    return ""

def gen_untold(self, f: FnInfo, ts: list[str], how: str) -> None:
    # a function of runtime mode that runtime.c calls or defines and RUNTIME does not name
    # (the dict's string hash, the format of a str): only LLVM's types check it (rtabi,
    # check_runtime), which tell int, float and a pointer apart, not a list from a str. So it
    # passes those alone
    if f.ll[1:] not in RTSYM:
        for t in ts:
            if t not in ("int", "float", "str", "None", RTPTR):
                self.err(f"{f.name}() is {how} with {typestr(t)}, which RUNTIME has no entry to check: a function of runtime mode that the compiler does not call takes and returns int, float, str, _rt.Ptr or None")

# ---- lowering: an IFn as LLVM text
