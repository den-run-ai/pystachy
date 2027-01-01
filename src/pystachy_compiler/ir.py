"""Typed IR records of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.specs import FXALL, OP_TEMPS, VALUE_AT
from src.pystachy_compiler.symbols import FnBuild, FnInfo


class Val:
    # (its bools last, sharing a word: 88 bytes, not 96, #1181)
    def __init__(self, v: str, t: str):
        self.v = v
        self.t = t
        self.infer_from = ""  # direct recursive call whose inferred return still defaults to None
        self.idslot = ""  # the box slot of the int or float variable it was read from (dyn_box: idbox)
        self.idheld = ""  # the box that slot held then, null where it held none yet (dyn_id_read)
        self.idgen = 0  # the stores into that slot that the compiler had emitted then (idstores)
        self.idcounter = ""  # local binding generation slot (possibly selected by a phi)
        self.idversion = ""  # that slot's generation at the read
        self.idfrom = ""  # the box of the Any value that an int or float was read from (dyn_box)
        self.held = ""  # the class, derived from t, of the object a local's read gives (held_class)
        self.lit = False  # a numeric literal's own value, as gen_expr made it (dyn_box: its constant box)
        self.idexact = False  # private call-result slot is null or this exact numeric object

    def identity(self, source: Val) -> Val:
        # A representation-only extraction keeps the binding that owns its number.
        # Arithmetic and conversions that change the Python value must not use this.
        self.idslot = source.idslot
        self.idheld = source.idheld
        self.idgen = source.idgen
        self.idcounter = source.idcounter
        self.idversion = source.idversion
        self.idfrom = source.idfrom
        self.idexact = source.idexact
        return self

    def renamed(self, v: str) -> Val:
        # the operand as value v, a new Val: an op may read one that others read too
        # (OPERANDS), which no pass changes in place
        x = Val(v, self.t)
        x.identity(self)
        x.lit = self.lit
        x.infer_from = self.infer_from
        return x


# What an operand's value (Val.v) may be, by kind (operand_kind): a value an instruction of the
# function defines (%t<n>), a parameter (%a<n>, its numeric identity companion %aid<n>, or the
# identity result %idret), a slot's register (slot_register: %<name>.<n>), a symbol of the module
# (@<name>), a constant (an int, a decimal float, true, false, null or undef), or one of three
# constant expressions over a symbol or a float's bits (constant_expression). The set is closed:
# the IR check rejects any other spelling, so an operand holds no instruction text. The
# spellings are still LLVM's, which lowering prints as they are.
OPERAND_VALUE = 0
OPERAND_PARAM = 1
OPERAND_SLOT = 2
OPERAND_GLOBAL = 3
OPERAND_CONST = 4
OPERAND_EXPR = 5
OPERAND_KINDS: list[str] = ["value", "param", "slot", "global", "const", "expr"]


def digits(v: str, lo: int, hi: int) -> bool:
    # v[lo:hi] is one decimal digit or more
    if lo >= hi:
        return False
    for j in range(lo, hi):
        c = ord(v[j])
        if c < 48 or c > 57:
            return False
    return True


def symbol_end(v: str, lo: int) -> int:
    # where the symbol @<name> that starts at v[lo] ends, or -1: its name is letters, digits
    # and _ . $ -
    if lo >= len(v) or v[lo] != "@":
        return -1
    j = lo + 1
    while j < len(v):
        c = ord(v[j])
        if not ((48 <= c <= 57) or (65 <= c <= 90) or (97 <= c <= 122) or c == 95 or c == 46 or c == 36 or c == 45 or c >= 128):
            break
        j += 1
    return j if j > lo + 1 else -1


def integer_end(v: str, lo: int) -> int:
    # where the decimal integer that starts at v[lo] ends, or -1
    j = lo + 1 if lo < len(v) and v[lo] == "-" else lo
    k = j
    while k < len(v) and 48 <= ord(v[k]) <= 57:
        k += 1
    return k if k > j else -1


def constant_expression(v: str) -> bool:
    # ptrtoint (ptr @G to i64), ptrtoint (ptr getelementptr (i8, ptr @G, i64 N) to i64): a
    # constant's address, or an address inside it, as a container slot's bits; and
    # bitcast (i64 N to double): a float that has no decimal spelling, by its bits
    if v.startswith("bitcast (i64 "):
        j = integer_end(v, 13)
        return j > 0 and v[j:] == " to double)"
    if v.startswith("ptrtoint (ptr getelementptr (i8, ptr "):
        j = symbol_end(v, 37)
        if j < 0 or not v.startswith(", i64 ", j):
            return False
        j = integer_end(v, j + 6)
        return j > 0 and v[j:] == ") to i64)"
    if v.startswith("ptrtoint (ptr "):
        j = symbol_end(v, 14)
        return j > 0 and v[j:] == " to i64)"
    return False


def operand_kind(v: str) -> int:
    # the kind of an operand's value (OPERAND_KINDS), or -1 if it has none
    n = len(v)
    if n == 0:
        return -1
    c = ord(v[0])
    if c == 37:
        if n > 2 and v[1] == "t" and digits(v, 2, n):
            return OPERAND_VALUE
        if (n > 2 and v[1] == "a" and digits(v, 2, n)) or (v.startswith("%aid") and digits(v, 4, n)) or v == "%idret":
            return OPERAND_PARAM
        j = n
        while j > 0 and 48 <= ord(v[j - 1]) <= 57:
            j -= 1
        return OPERAND_SLOT if j < n and j >= 3 and v[j - 1] == "." else -1
    if c == 64:
        return OPERAND_GLOBAL if symbol_end(v, 0) == n else -1
    if v == "true" or v == "false" or v == "null" or v == "undef":
        return OPERAND_CONST
    j = integer_end(v, 0)
    if j == n:
        return OPERAND_CONST
    if j > 0 and v[j] == "." and j + 1 < n:
        # a decimal float: digits, a point, digits, and an exponent if it has one
        k = j + 1
        while k < n and 48 <= ord(v[k]) <= 57:
            k += 1
        if k == j + 1:
            return -1
        if k == n:
            return OPERAND_CONST
        if v[k] == "e" and k + 1 < n:
            k += 2 if v[k + 1] == "+" or v[k + 1] == "-" else 1
            return OPERAND_CONST if digits(v, k, n) else -1
        return -1
    return OPERAND_EXPR if constant_expression(v) else -1


class Data:
    # Immutable module data: string bytes, callable/exception references, constant tuple slots
    # (whose type its text is), or pointer-free scalar slots copied into fresh lists; and runtime
    # mode's statics, a word each that its functions write (_rt.static).
    # LLVM's concrete layout and declaration syntax belong to lower_module.
    def __init__(self, kind: str, name: str):
        self.kind = kind
        self.name = name
        self.text = ""
        self.refs: list[str] = []
        self.items: list[Val] = []  # typed constant slots; listdata permits only int/float/bool


NONUMS: list[int] = []
NOVALS: list[Val] = []
NOLABELS: list[str] = []
# Value n's name, %t<n>, and the numbers of an op that defines value n alone, [n]: each made at
# its first use and shared from then on. No code changes an op's numbers in place (a pass gives
# an op a new list), and a str never changes, so sharing them changes nothing the IR says; but
# an op and the values that name it no longer make a list and strs of their own. The program's
# IR stays until it is lowered, and every collection marks all of it: with the collector
# running every 5,000 allocations (gc-self), those objects made its cost grow with the square
# of the compiler's size (#1181)
TMPNAMES: list[str] = []
# Block n's label, L<n> (Gen.label), made once and shared: each function numbers its values and
# blocks from 1 again, and made its labels anew, which every collection then marked (#1181)
LABELNAMES: list[str] = []
ONENUMS: list[list[int]] = []


def merged_blocks(fn: IFn, lines: bool) -> dict[str, bool]:
    # The shared raise blocks (IFn.cold) whose ops may have no line: with line tables (lines),
    # Gen.function_body gives one the line of its checks, which is 0 in a check the compiler
    # generated. A function the compiler built locates every other op
    merged: dict[str, bool] = {}
    if lines:
        for key in fn.cold:
            merged[fn.cold[key]] = True
    return merged


def tmpname(n: int) -> str:
    if n < 0:
        return f"%t{n}"
    while len(TMPNAMES) <= n:
        TMPNAMES.append(f"%t{len(TMPNAMES)}")
    return TMPNAMES[n]


def labelname(n: int) -> str:
    if n < 0:
        return f"L{n}"
    while len(LABELNAMES) <= n:
        LABELNAMES.append(f"L{len(LABELNAMES)}")
    return LABELNAMES[n]


def tmp_number(v: str) -> int:
    # n where v is a value's name %t<n> (tmpname), as int(v[2:]) reads it where v[2:] is digits,
    # else -1: without the slices of v that the passes made for each operand they looked at (#1181)
    if not v.startswith("%t") or len(v) < 3 or len(v) > 20:
        return -1
    n = 0
    for j in range(2, len(v)):
        d = ord(v[j]) - 48
        if d < 0 or d > 9:
            return -1
        n = n * 10 + d
    return n


def label_number(l: str) -> int:
    # n where l is a block's label L<n> (labelname), else -1
    if not l.startswith("L") or len(l) > 20 or not digits(l, 1, len(l)):
        return -1
    n = 0
    for j in range(1, len(l)):
        n = n * 10 + ord(l[j]) - 48
    return n


def one_num(n: int) -> list[int]:
    if n < 0:
        return [n]
    while len(ONENUMS) <= n:
        ONENUMS.append([len(ONENUMS)])
    return ONENUMS[n]


def one_nums_intact() -> bool:
    # (what Gen.program checks once the program is lowered: no op changed a shared list)
    for n in range(len(ONENUMS)):
        if len(ONENUMS[n]) != 1 or ONENUMS[n][0] != n:
            return False
    return True


def plain_operand(v: Val) -> bool:
    # v holds only its value and type: none of the facts that gen_expr and dynamic Any give a Val
    return not v.lit and not v.idexact and v.idgen == 0 and v.infer_from == "" and v.idslot == "" and v.idheld == "" and v.idcounter == "" and v.idversion == "" and v.idfrom == ""


# The plain operands (plain_operand) of the functions the frontend completed, one Val for each
# type and value, which every op that reads it shares (share_operands). The program's IR stays
# until it is lowered and each collection marks all of it: one Val each time an op read a value
# made operands the largest set of objects that gc-self marks (#1181). Passes that change an
# operand make a new Val (Val.renamed, emission.retyped); operands_intact checks that they did
OPERANDS: dict[str, dict[str, Val]] = {}


def share_operands(fn: IFn) -> None:
    for b in fn.blocks:
        for i in b.code:
            a = i.a
            for j in range(len(a)):
                v = a[j]
                if not plain_operand(v):
                    continue
                if v.t not in OPERANDS:
                    OPERANDS[v.t] = {}
                if v.v not in OPERANDS[v.t]:
                    OPERANDS[v.t][v.v] = Val(v.v, v.t)
                a[j] = OPERANDS[v.t][v.v]


def rename_loops(fn: IFn, names: dict[str, str]) -> None:
    # fn's loop records (Loop.stop, seqs) read the values names renames, as its ops do now
    for lp in fn.loops:
        if lp.stop.v in names:
            lp.stop = lp.stop.renamed(names[lp.stop.v])
        for k in range(len(lp.seqs)):
            if lp.seqs[k].v in names:
                lp.seqs[k] = lp.seqs[k].renamed(names[lp.seqs[k].v])


def operands_intact() -> bool:
    # (what Gen.program checks once the program is lowered: no pass changed a shared operand)
    for t in OPERANDS:
        byv = OPERANDS[t]
        for v in byv:
            w = byv[v]
            if w.t != t or w.v != v or not plain_operand(w):
                return False
    return True


class Ins:
    # one instruction: op decides which fields mean something
    def __init__(self, op: str, t: str, s: str):
        # its source location, as an MLIR operation's loc: the line of the statement it
        # implements, numbered as diagnostics.LINES numbers lines (a file's index * LINES + its
        # line). The frontend gives every op it builds, a slot too, the line it is compiling
        # (Gen.add): a function's prologue (its entry depth, parameter stores, cells) compiles
        # at its def's line, and module code's at its block's, line 1, which is numbered in the
        # main program's file whatever the module (as LLVM line tables place module code). A
        # pass gives an op it makes the line of the op it derives from, as an MLIR rewriter
        # gives the replaced op's location. 0 is an unknown location, which no op of the
        # compiler's has (IFn.located). Only LLVM line tables (PYSTACHY_DEBUG_LINES=1) read it
        self.line = 0
        self.op = op  # a key of IROPS
        self.t = t  # its result type ("" if it defines no value; an rt op's as RUNTIME spells it), a slot's type
        # slot.pack/unpack keep the native type T in the operand/result and the packed slot *T, the
        # eight-byte word that holds it, on the other side; %slot is a word that claims no type (a
        # box's payload bits, a runtime word). Only LLVM lowering chooses its bitcast.
        # union.tag reads a nonoptional union's tag; union.payload reads its member's
        # packed slot *s (s: member type, r: address then payload). Narrowing proves those reads safe.
        # union.raw copies those bits without claiming a member (s: empty); its tag travels
        # with the bits when unionslots splits storage or rebuilds a box.
        # dyn.type reads a dynamic value's DynType pointer and dyn.payload its packed slot *s (s: the type
        # a test proved it holds, r: address then payload); the box never changes (dynamic.py).
        # dyn.raw reads opaque identity bits with no member claim (s: empty), for
        # direct integer equality only; r is again the address then payload.
        # num.cast promotes one numeric operand; num.cmp records the source comparison
        # in s and compares two operands of the same native numeric type.
        # empty.kind fixes a fresh dict/set result's key layout, using its typed
        # operand or the deferred type hole k; it never retypes a filled container.
        # mem.load/store transfer native values through an address of type &<native>.
        # Their effects retain local/global/field/unknown address classification.
        # mach.load/store additionally access runtime headers, closure slots and byte
        # buffers through %ptr. s is finite metadata: length, length.range, bytes or empty.
        # mach.addr computes an indexed address: s is its machine element type, a holds
        # the pointer and int index, and k is the inbounds flag. No LLVM text is retained.
        # int.ucmp retains unsigned order semantics for native int bounds checks.
        # ptr.cmp tests native reference identity (==/!=), including None's null.
        # alloc.fixed keeps the class or fixed tuple type; lowering computes its byte size.
        # tuple.load/store use a fixed tuple operand, k: item index, s: native item type.
        # They transfer an opaque slot; r holds its address, then the loaded slot if any.
        # text immediate: a slot's name; an rt op's RUNTIME key; the
        # symbol a call calls; the module an init runs; a check's message "Kind: text"; the
        # exception a raise raises; ovf's operator + - *
        self.s = s
        # int immediate: a slot's kind (1: an "is assigned" flag, 2: a stack tuple; slot_register),
        # a hole (Gen.holes, from 1), the layout index or a finite machine-address flag
        self.k = 0
        # an rt op's descriptor of the static type it works on (for its # parameter): RUNTIME's U?
        # is U when it holds a class (O<id>), or an exception (E) in a program that makes objects of
        # exception classes; a call's "inline" where listguard's copy of a loop marks it to be
        # inlined (alwaysinline: gen_listguard)
        self.x = ""
        self.r: list[int] = NONUMS  # the numbers of the values it defines, given when it was built
        self.a: list[Val] = NOVALS  # operands, in evaluation order (an rt op's typed as RUNTIME spells its parameters)
        self.b: list[str] = NOLABELS  # labels: the successors of br, cbr and check; a phi's predecessors


# each slot's register by its kind, name and number, and each parameter's name and its
# identity companion's, by position: made once, as every proof and every pass's verification
# names them again (PYSTACHY_IRCHECK, #1644), as tmpname's are
SLOT_FLAGS: dict[str, dict[int, str]] = {}
SLOT_STACK: dict[int, str] = {}
SLOT_NAMES: dict[str, dict[int, str]] = {}
PARAMS: list[str] = []
PARAM_IDS: list[str] = []
ADDRESSES: dict[str, str] = {}
POINTEES: dict[str, str] = {}


def slot_register(i: Ins) -> str:
    # the register that lowering allocates for a slot op, which every analysis of slots must
    # name the same way: a local's "is assigned" flag and its numeric identity companions share
    # its number, so a slot's number alone is no name (a stack tuple's register is its value)
    n = i.r[0]
    if i.k == 2:
        if n not in SLOT_STACK:
            SLOT_STACK[n] = f"%stk.{n}"
        return SLOT_STACK[n]
    if i.k == 1:
        if i.s not in SLOT_FLAGS:
            SLOT_FLAGS[i.s] = {}
        if n not in SLOT_FLAGS[i.s]:
            SLOT_FLAGS[i.s][n] = f"%{i.s}.def.{n}"
        return SLOT_FLAGS[i.s][n]
    name = i.s if i.s != "" else "h"
    if name not in SLOT_NAMES:
        SLOT_NAMES[name] = {}
    if n not in SLOT_NAMES[name]:
        SLOT_NAMES[name][n] = f"%{name}.{n}"
    return SLOT_NAMES[name][n]


def param_name(j: int, identity: bool) -> str:
    # parameter j's value (%aJ), or its identity companion's (%aidJ)
    while len(PARAMS) <= j:
        PARAMS.append(f"%a{len(PARAMS)}")
        PARAM_IDS.append(f"%aid{len(PARAM_IDS)}")
    return PARAM_IDS[j] if identity else PARAMS[j]


def address_type(t: str) -> str:
    # &t, the type of an address of a t
    if t not in ADDRESSES:
        ADDRESSES[t] = "&" + t
    return ADDRESSES[t]


def pointee_type(t: str) -> str:
    # u, the type of what an address of type t (&u) holds, made once: a load's result type,
    # which its op then holds (#1181)
    if t not in POINTEES:
        POINTEES[t] = t[1:]
    return POINTEES[t]


class Blk:
    # one basic block, which becomes one LLVM block
    def __init__(self, label: str):
        self.label = label  # "entry", "L<n>", or "" for one LLVM starts after a terminator
        self.code: list[Ins] = []
        # where an exception raised here goes: the landing block of the innermost try statement
        # of its function around it, or "" (it leaves the function)
        self.handler = ""
        # opened after an expression raised, for the code that uses its value, which nothing
        # branches to (gen_class_new): an expression statement that leaves it empty ends it
        self.dead = False


class Loop:
    # the shape of one loop, for loop passes and structured backends; lowering ignores it
    def __init__(self, kind: str, head: str, body: str, step: str, brk: str):
        self.kind = kind  # "while" "range" "rrange" "seq"
        self.mode = ""  # seq: "" enumerate zip reversed items keys values
        self.head = head  # the block that tests whether to go on
        self.body = body  # the block where its body starts
        self.step = step  # continue's target
        self.exit = brk  # break's target, after the else block
        self.seqs: list[Val] = []  # what a seq loop steps through
        # a seq loop's test of each of seqs leads to a block (tests) where the item it takes is the
        # one at idx (a list's, a str's or a tuple's index: 0 <= idx < its length when it was tested)
        self.tests: list[str] = []
        self.idx: list[str] = []
        self.ctr = ""  # the slot of its counter or index
        self.stop = Val("", "")  # a range loop's stop, evaluated once
        self.nonnegative = False  # range: a nonnegative constant start and positive constant step


class Try:
    # the shape of one try statement, for structured backends; lowering needs only Blk.handler
    def __init__(self, body: str):
        self.body = body  # the block where its body starts
        self.landing = ""  # the landing block of its except clauses ("" without them)
        self.final = ""  # the landing block of its finally block ("" without one)
        self.orelse = ""  # the block where its else block starts ("" without one)
        self.exit = ""  # where the normal path goes on: the copy of its finally block starts there


class IFn:
    # one compiled function: a function, a method, a module's code, a helper or a template's function
    def __init__(self, f: FnInfo):
        self.f = f  # f.ret is final once the IFn is complete
        # what the frontend keeps of the body while it builds it (symbols.FnBuild): no pass,
        # analysis or lowering reads it
        self.build = FnBuild()
        self.ps: list[int] = []  # the indices of its parameters that are passed (a None-typed one is not)
        self.slots: list[Ins] = []  # entry-block storage ("slot" ops)
        self.blocks: list[Blk] = [Blk("entry")]
        self.loops: list[Loop] = []
        # message "Kind: text" -> the label of the block that raises it: one per function and
        # message, numbered at the first check of it, and placed after the function's code
        self.cold: dict[str, str] = {}
        # inside a try statement, a message's key is "<landing> <message>", and its cold block raises
        # the message to that landing block: the key -> the landing block
        self.coldh: dict[str, str] = {}
        self.tries: list[Try] = []
        self.pads = False  # whether it keeps landing pads (once the exception passes have run)
        # Native recursion counts the activations of source functions that recursion can
        # repeat (Gen.recursionscope), never dispatch adapters: counted is whether this is
        # a source function until that pass decides, then whether it counts. rdepth is the
        # entry op's value, the depth every local landing restores (landed: some landing
        # does); a generator refreshes gdepth on each resume, since it may have another caller.
        self.counted = False
        self.rdepth = ""
        self.landed = False
        self.gdepth = ""
        self.resumes = False  # whether it resumes or drops a generator (Gen.recursionscope looks for the sites)
        self.setslimit = False  # whether it calls sys.setrecursionlimit, which reads the depth (Gen.recursionscope)
        # its effect summary (FX bits): every letter (but N) until Gen.effects computes it, once
        # the whole program is built
        self.fx: int = FXALL
        # the last number its builder gave (%tN, LN, %name.N), once it is complete: a pass that
        # adds values or blocks numbers them after it (the IR check checks that none is above it)
        self.n = 0
        # the numbers given to its casts (Gen.number_casts, cast_number), which lowering takes
        # out with them (IRModule.erase_casts); n less these counts what it would have numbered had it
        # made no cast (real_n)
        self.casts: list[int] = []
        # a closure's: the words of its environment that hold the address of a cell which only
        # the function that owns the variable stores (no nested function assigns it, nonlocal)
        # and whose owner cannot run during a call that the closure makes (it is no generator
        # that the call may resume): a call keeps what the proofs know of such a cell
        # (owned_cell_casts; docs/typed-ir.md#what-the-check-trusts)
        self.ownedcells: list[int] = []
        self.fa: dict[str, bool] = {}  # the values that are addresses of an object's field or flag (Gen.fgep)
        # a generator function's (FnInfo.gen): a presplitcoroutine, whose gen.start op ends its entry
        # block. With exceptions on (Gen.eh): gpad, the landing block around its body (it finishes
        # the generator: PEP 479, close), gbase, the slot of the unwind actions' depth when it was
        # last resumed (its try statements' marks are relative to it), and gsaved, the slot of the
        # unwind actions it set aside while suspended (FnInfo.gwith)
        self.coro = False
        self.gpad = ""
        self.gbase = ""
        self.gsaved = ""
        self.gnone = False  # some way out of it returns no value (gen_none_end)
        # FnInfo.gtry: the slots of the exception being handled where it was last resumed (its
        # resumer's), and of its own where it suspended in an except clause or a finally block
        self.gouter = ""
        self.ghand = ""
        # whether each of its ops records its source line (Ins.line), which the verifier then
        # requires: true of every function the compiler builds (Gen.enter, callback versions).
        # IR written by hand (tools/typed_ir_text.py) may leave lines unknown, as MLIR's
        # verifier accepts an unknown location
        self.located = False
        # the registers of its slots that Gen.keep_bindings leaves alone: a comprehension
        # variable's, whose binding ends with its comprehension, and those of names that del or
        # the end of an except clause unbinds, whose slots still hold what they held (#2148)
        self.unkept: dict[str, bool] = {}
        # the slot whose binding each rebinding of a name to another type ends (local_versions),
        # by the register of the name's new slot: keep_bindings clears the old slot at the first
        # store into the new one, as CPython's store drops the object it held
        self.retired: dict[str, str] = {}


def cast_number(fn: IFn) -> int:
    # the number of a cast that a pass adds to fn, after its other numbers (IFn.casts)
    fn.n += 1
    fn.casts.append(fn.n)
    return fn.n


def real_n(fn: IFn) -> int:
    # how many numbers fn would have had had no cast been made (IFn.casts): what a pass's limit on
    # a function's size reads, which no cast may change
    return fn.n - len(fn.casts)


def real_ops(code: list[Ins]) -> int:
    # how many of the ops of code lowering prints: no cast (IRModule.erase_casts), which a pass's limit
    # on a loop's or a function's size does not count
    n = len(code)
    for i in code:
        if i.op == "cast":
            n -= 1
    return n


def owned_cell_casts(fn: IFn) -> dict[str, bool]:
    # the casts of fn that make the address of a cell whose word fn.ownedcells names: of the
    # word that a mach.load reads at a mach.addr of fn's environment at one of those indexes
    out: dict[str, bool] = {}
    if len(fn.ownedcells) == 0:
        return out
    envs: dict[str, bool] = {}
    for i in fn.slots:
        if i.t == "env" and len(i.r) == 1:
            envs[slot_register(i)] = True
    loaded: dict[str, bool] = {}
    addrs: dict[str, bool] = {}
    words: dict[str, bool] = {}
    for b in fn.blocks:
        for i in b.code:
            if i.op == "mem.load" and len(i.a) == 1 and i.a[0].v in envs and i.t == "env":
                loaded[tmpname(i.r[0])] = True
    for b in fn.blocks:
        for i in b.code:
            if i.op == "mach.addr" and len(i.a) == 2 and i.a[0].v in loaded and i.a[1].v.isdigit() and int(i.a[1].v) in fn.ownedcells:
                addrs[tmpname(i.r[0])] = True
    for b in fn.blocks:
        for i in b.code:
            if i.op == "mach.load" and len(i.a) == 1 and i.a[0].v in addrs:
                words[tmpname(i.r[0])] = True
    for b in fn.blocks:
        for i in b.code:
            if i.op == "cast" and len(i.a) == 1 and i.a[0].v in words and len(i.r) == 1:
                out[tmpname(i.r[0])] = True
    return out


def value_definitions(fn: IFn, types: dict[str, str], makers: dict[str, str], with_makers: bool = True) -> None:
    # The type that each value of fn has where it is defined (types) and what defines it (makers:
    # its op, "slot" or "param"; with_makers False: types alone, makers left as it is): a result of
    # an op (but its lowering's temporaries, OP_TEMPS; ovf's second is its bool flag), a parameter
    # (its identity companion a dyn, and the identity result's address a &dyn), or a slot's register
    # (the address &T of its slot of T; a stack tuple's register is its value). Symbols and
    # constants have no definition here.
    for i in fn.slots:
        reg = slot_register(i)
        types[reg] = i.t if i.k == 2 else address_type(i.t)
        if with_makers:
            makers[reg] = "slot"
    for j in range(len(fn.f.ptypes)):
        types[param_name(j, False)] = fn.f.ptypes[j]
        types[param_name(j, True)] = "dyn"
        if with_makers:
            makers[param_name(j, False)] = "param"
            makers[param_name(j, True)] = "param"
    types["%idret"] = "&dyn"
    if with_makers:
        makers["%idret"] = "param"
    for b in fn.blocks:
        for i in b.code:
            k = 0
            for j in range(len(i.r)):
                if i.op in OP_TEMPS and j in OP_TEMPS[i.op]:
                    continue
                name = tmpname(i.r[j])
                types[name] = "bool" if i.op == "ovf" and k == 1 else i.t
                if with_makers:
                    makers[name] = i.op
                k += 1


class Lookup:
    # a dict.has or dict.getitem (op, at position x of block blk of its IFn) of key k in dict d,
    # given as their canonical values (Gen.canon): a getitem or a set of the same d and k after
    # it may reuse the entry it finds (Gen.dictfuse)
    def __init__(self, op: Ins, blk: int, x: int, d: str, k: str):
        self.op = op
        self.blk = blk
        self.x = x  # its position in the block
        self.d = d
        self.k = k
        self.e = 0  # the number of the entry's index (%tN), once an op reuses it


class Values:
    # which values of an IFn are equal (Gen.canon), for dictfuse: each value's canonical value
    def __init__(self, fn: IFn, pl: dict[str, list[int]]):
        self.fn = fn
        self.pl = pl  # the blocks that branch to each block (Gen.preds)
        # by the number of a value an operation defines: its block * stride + its position
        # there (-1 for the other numbers), stride being more than the ops of any block (a block of
        # 50 xors a line for 24,000 lines holds more than 2^20)
        self.at: list[int] = [-1] * (fn.n + 1)
        self.stride = 1
        for b in fn.blocks:
            if len(b.code) >= self.stride:
                self.stride = len(b.code) + 1
        self.cn: dict[str, str] = {}  # value -> its canonical value, once asked
        self.same: dict[str, str] = {}  # a computation's text, with canonical operands -> the first value of it
        self.text: dict[str, str] = {}  # and that value -> the text
        self.fieldtype: dict[str, str] = {}  # canonical field address -> declared class
        self.fieldindex: dict[str, int] = {}  # canonical field address -> member index
        self.depth = 0  # how many calls of Gen.canon are under way (at most CANON_DEPTH)
        self.casts: dict[str, str] = {}  # a cast's value -> the value it reads, which Gen.canon makes it
        for j in range(len(fn.blocks)):
            code = fn.blocks[j].code
            for x in range(len(code)):
                i = code[x]
                if i.op == "cast" and len(i.r) == 1:
                    self.casts[tmpname(i.r[0])] = i.a[0].v
                how = VALUE_AT.get(i.op, 0)
                if how == 1 and len(i.r) == 1:
                    self.at[i.r[0]] = j * self.stride + x
                elif how == 2 and len(i.r) == 2:
                    self.at[i.r[1]] = j * self.stride + x
                elif how == 3:
                    for r in i.r:
                        self.at[r] = j * self.stride + x
