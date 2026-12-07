"""Code-generator state records of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.ir import Blk, IFn, Loop, Try, Val
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.syntax import Node


class DMemo:
    # what Gen.dmemo remembers of a node for the statement being compiled (Node.memo is its index
    # + 1): its dry-run type (Gen.dyn_dry, once dried), whether it holds an empty display that
    # nothing in it types (Gen.dyn_untyped_empty: -1 until asked) and the names that its :=
    # expressions bind (Gen.dyn_walrus, once walked). A display nested n deep asks each of these
    # of its items again at each level that compiles it, which without them took time cubic in n.
    # The dry run's narrowing is kept with its type (Gen.dyn_narrowing): only where that holds
    # again does a dry run take the type for the item's compilation (Gen.dyn_dried)
    def __init__(self, n: Node) -> None:
        self.n = n
        self.dry = ""
        self.dried = False
        self.narrowing = "\t"
        self.empty = -1
        self.walrus: list[str] = []
        self.walked = False


class IterArg:
    # A consumer's next argument: evaluate it after its iterator is constructed, before traversal.
    # Capture keeps the node's children as original values instead of storing them in a tuple,
    # whose numeric slots do not retain the identity of a consumer's default argument.
    # With split, a label, there is none: the code after the iterator is constructed goes on at
    # split, and the traversal waits at trav for a branch to it (the consumer's turn to iterate).
    def __init__(self, node: Node):
        self.node = node
        self.value = Val("", "")
        self.capture = False
        self.values: list[Val] = []
        self.split = ""
        self.trav = ""


class Reduce:
    # sum(), min() or max() of a generator, whose items are added or compared as they come
    # (Gen.reduce): its accumulators are made as the item is compiled, once its type is known, and
    # set at the IterArg's split, which runs after the iterator is made and before the traversal
    def __init__(self, name: str, stt: str):
        self.name = name
        self.stt = stt  # sum's start: its type, or "" where none is given
        self.t = ""  # the items' type
        self.acc = ""  # the sum so far, or the item kept (or the list of the items, collect)
        self.identity = ""  # min/max numeric selected item's box in a dynamic program graph
        self.comp = ""  # a float sum's compensation, as runtime.c's fsum keeps it (Neumaier's)
        self.first = ""  # no item yet: min and max, and a float sum from an int start
        self.collect = False  # min() or max() of items runtime.c compares (pys_list_minmax)
        # a sum of a union's numbers (Gen.sum_union_item): acc the int sum, facc the float sum,
        # isf whether a float came (CPython's float phase, which comp compensates)
        self.facc = ""
        self.isf = ""
        self.phase = ""  # dynamic sum: in-range int, compensated float, or generic addition
        # a sum of objects (Gen.sum_object_item): start its start's slot, first whether no item
        # was added yet, acc the sum so far, of type sumt, which the first addition gives
        self.start = ""
        self.sumt = ""


class SetArg:
    # An argument of a set method that takes several iterables, evaluated with the others before
    # the method iterates any: v, the value of an iterable, or gen, a generator expression whose
    # iterator was made then (arg split), whose traversal starts at arg.trav and comes back to back.
    def __init__(self, v: Val, gen: Node):
        self.v = v
        self.gen = gen
        self.arg = IterArg(gen)
        self.back = ""


class SeqStart:
    # The state of a for loop's iterators (Gen.for_seq), each taken when the iterator is made, as
    # CPython's records it: a sequence's length then (used), and the position it reads next (st):
    # a dict's or a set's slot, a list's or a str's length for reversed() (else unused).
    def __init__(self) -> None:
        self.st: list[str] = []
        self.used: list[str] = []


class FmtArgs:
    # The arguments of a str.format() call with a constant format (Gen.str_format), evaluated:
    # the positional ones (pos), then a list of those that a list's * gives at run time (rest),
    # the keywords by name (kwn, kwv) and a dict that ** gives (kd); format_map()'s mapping is
    # kd, with mapping set. auto: CPython's AutoNumber, its state (0 none yet, 1 automatic,
    # 2 manual) and the next automatic index.
    def __init__(self, who: str) -> None:
        self.who = who
        self.pos: list[Val] = []
        self.rest = Val("", "")
        self.kwn: list[str] = []
        self.kwv: list[Val] = []
        self.kd = Val("", "")
        self.mapping = False
        self.auto: list[int] = [0, 0]


class StopCatch:
    # The handler of the StopIteration that a loop's __next__ calls (or next(it, default)'s)
    # raise at the end of the items (Gen.stop_catch): the try's mark and the exception being
    # handled, taken before the first call, the slot its landing block stores the exception in,
    # that block's label, and its try's shape (whose body is the first call's block)
    def __init__(self, mark: Val, old: str, slot: str, landing: str):
        self.mark = mark
        self.old = old
        self.slot = slot
        self.landing = landing
        self.tr = Try("")


class Exit:
    # what leaving a block through break, continue or return first does (Gen.exits)
    def __init__(self, kind: str, v: str, handler: str):
        # "with": close the file v; "handler": restore v as the exception being handled (and unbind
        # name); "finally": run body, as where its try statement is: in nloops loops and nexcs
        # except clauses. It runs under handler, the landing block around the construct
        self.kind = kind
        self.v = v
        self.handler = handler
        self.name = ""
        self.body: list[Node] = []
        self.nloops = 0
        self.nexcs = 0
        self.entry = ""  # a finally block compiled once (Gen.try_): where it starts, ""  if each way out has a copy
        self.sel = ""  # the slot of the way out it goes on to, an index into conts
        self.conts: list[str] = []


class Frame:
    # the code generator's state for one function, saved while it compiles another
    def __init__(self, curfn: FnInfo, fn: IFn, blk: Blk):
        self.fn = fn
        self.blk = blk
        self.ltype: dict[str, str] = {}
        self.lreg: dict[str, str] = {}
        self.gdecl: dict[str, bool] = {}
        self.assigned: dict[str, bool] = {}
        self.compvars: dict[str, int] = {}
        self.loops: list[Loop] = []
        self.exits: list[Exit] = []
        self.wdepth: list[int] = []
        self.handler = ""
        self.excs: list[Val] = []
        self.shadows: list[list[str]] = []
        self.lcs: list[str] = []
        self.lct: list[str] = []
        self.lcsoft: list[bool] = []
        self.ret = ""
        self.retann = False
        self.nn: dict[str, bool] = {}
        self.dynints: dict[str, bool] = {}
        self.selfname = ""
        self.uflags: dict[str, bool] = {}
        self.lflag: dict[str, str] = {}
        self.iflag: dict[str, str] = {}
        self.appends: dict[str, bool] = {}
        self.owned: dict[str, str] = {}
        self.idbox: dict[str, str] = {}
        self.idstores: dict[str, int] = {}
        self.cells: dict[str, str] = {}
        self.nlw: dict[str, bool] = {}
        self.nonevars: dict[str, int] = {}
        self.nonesites: dict[str, list[Node]] = {}
        self.nonepending: dict[str, bool] = {}
        self.narrowed: dict[str, str] = {}
        self.preadn: list[Node] = []
        self.preadv: list[Val] = []
        self.preads: list[int] = []
        self.preadb: list[str] = []
        self.pdoms: dict[str, bool] = {}
        self.psess: list[int] = []
        self.pfield = ""
        self.lkk: dict[str, str] = {}
        self.branch = 0
        self.modlevel = False
        self.lenient = False
        # the state of the operation that the function was compiling when it compiled another,
        # which that function must neither see nor change (#822): dry()'s depth, a return's value
        # while leave() compiles finally blocks, the comparison with None and the lookup key being
        # compiled, the copies unrolled loops make and the expression statement
        self.drying = 0
        self.carried = Val("", "")
        self.nonecmp = False
        self.fieldcmp = False
        self.rolex = ""
        self.cmpnode = Node("", "", 0)
        self.stkkey = Node("", "", 0)
        self.reflcopies = 1
        self.stmtexpr: Node | None = None
        self.dmemo: list[DMemo] = []
        self.n = 0
        self.cur = ""
        self.term = False
        self.line = 0
        self.curfn = curfn


class Round:
    # What discover starts from (Gen.round_mark): where it ends with joins that only its own code
    # read, it is compiled again from this in the same generator with them (Gen.discover_again),
    # as the program's next pass would compile it, instead of the program from its start (#1804).
    # t is a function body's start (tried_back takes its registries back); the rest is what no
    # body's back-out takes back: the state discover's own code sets, and fields of the records
    # declarations made, which code writes as it compiles
    def __init__(self, t: Tried) -> None:
        self.t = t
        self.sizes: list[int] = []  # (inited, adrets, reds, refltexts, classes, specdone, nts, lazy, funcs, lazyat)
        self.dynsig = ""
        self.ntag = 0
        self.lambdas = 0  # (syntax.LAMBDAS[0], which discover_again requires unchanged)
        self.nonepending: dict[str, bool] = {}
        self.elsebrks: list[dict[str, str]] = []
        self.gencallf: FnInfo | None = None
        self.gencall = ""
        # (made once and then reused: what made them, a global or a constant, the rewind takes back)
        self.declflag = False
        self.exctree = ""
        self.ntdflts: dict[str, str] = {}
        self.clsann = -1
        self.clsused: dict[int, bool] = {}
        # (by function or global: empty returns' holes and their adopted types, guesses, key kinds)
        self.qret: dict[str, str] = {}
        self.qholes: dict[str, list[int]] = {}
        self.qforward: dict[str, bool] = {}
        self.qused: dict[str, str] = {}
        self.qroot: dict[str, FnInfo] = {}
        self.guessed: dict[str, str] = {}
        self.gkk: dict[str, str] = {}
        self.origin: dict[str, str] = {}
        self.twin_of: dict[str, str] = {}
        self.twin_set: dict[str, list[str]] = {}
        self.fns: list[FnInfo] = []
        self.lastikey: list[str] = []
        self.mayd: list[int] = []
        self.keyread: list[int] = []
        self.idnames: list[dict[str, bool]] = []
        self.stk: list[int] = []
        self.stknames: list[dict[str, bool]] = []
        self.cls: list[ClassInfo] = []
        self.specs: list[dict[str, str]] = []
        self.nspec: list[int] = []


class Tried:
    # what compiling a function body starts from (Gen.tried): where an optional attempt made in it
    # (Gen.xtry) fails, the body is compiled again from this, with that attempt declined
    # (Gen.redeclined), as the program's next pass would compile it
    def __init__(self, previous: str, fr: Frame) -> None:
        self.attempt = ""  # (the attempt that failed in it)
        self.previous = previous  # (xtry as it started: the attempt it is compiled in, if any)
        self.fr = fr
        self.building: dict[str, bool] = {}
        self.making = 0
        self.specing: dict[str, str] = {}
        self.declined: dict[str, bool] = {}  # (newx as it started)
        # the sizes of the registries and logs that only grow, and the counters and flags it may
        # change (Gen.tried_back)
        self.sizes: list[int] = []
        self.counts: list[int] = []
        self.anyopt = False
        self.convedge = ""
        # (what is made once and then reused, whose global or constant the back-out takes back:
        # Gen.exctree, declflag and the size of ntdflts)
        self.exctree = ""
        self.declflag = False
        self.ntdflts = 0
        # (Gen.soft and Gen.mcall as it started: the nodes code compares with by identity)
        self.soft = Node("", "", 0)
        self.mcall: Node | None = None
        # (Gen.hintn as it started, and the joins found before it: newhints)
        self.hintmark = 0
        self.joins: dict[str, str] = {}
