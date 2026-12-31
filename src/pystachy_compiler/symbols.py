"""Function, closure and class records of the self-hosting Pystachy compiler."""
from __future__ import annotations
from src.pystachy_compiler.syntax import Node


class FnBuild:
    # What the frontend keeps of one function body while it builds it (IFn.build), beside the
    # IR it builds: no pass, analysis or lowering reads it. Frame retains it with its IFn during
    # nested compilation, and a retry gets a fresh one.
    def __init__(self):
        # Syntax-only names bound outside except targets, built lazily by bind_as. dry() may
        # retain the index: it depends on no inferred or speculative state.
        self.otherbinds: dict[str, bool] | None = None
        self.numeric_only = False  # function_body proved local numeric identity unobservable
        self.scalar_reads = False  # scoped numeric arithmetic/comparison; no operand identity escapes
        # Lazy numeric field locals (Gen.lazy_fields): local -> the parameter whose field it reads,
        # that field, its bit in lazymasks, and its "shares the field's object" flag slot
        self.lazyobj: dict[str, str] = {}
        self.lazyfield: dict[str, str] = {}
        self.lazybit: dict[str, int] = {}
        self.lazyflag: dict[str, str] = {}
        # its bindings so far (store_name counts them), and their count where it began to share:
        # a rebinding ends sharing without storing to the flag, which would make a loop peel
        self.lazyrev: dict[str, str] = {}
        self.lazygen: dict[str, str] = {}
        self.lazyreads: list[Node] = []  # the x = o.f statements that share without a box
        self.lazywbs: list[Node] = []  # the o.f = x statements that write such a local back
        self.lazylines: dict[int, list[Node]] = {}  # statements by line, and the lazy locals
        self.lazymasks: dict[int, list[int]] = {}  # live where each starts (analysis.lazy_block)
        self.lazyoff = 0  # inside a while loop whose test may run code: no sharing starts
        self.lazywb = ""  # the local whose write-back setfield is compiling
        self.idmove = False  # a lone assignment stores a call's result (dyn_id_store)
        self.idpass = False  # a copy or argument moves a local (Gen.id_move)
        self.movebit: dict[str, int] = {}  # locals a read may move: their bits in lazymasks
        # Identity liveness (Gen.id_live): the int and float locals' bits, and where each statement
        # starts and ends, whose objects may still be observed (analysis.id_block)
        self.idbit: dict[str, int] = {}
        self.idlines: dict[int, list[Node]] = {}
        self.idmasks: dict[int, list[int]] = {}
        self.idstmt: Node | None = None  # the statement being compiled, where movebit has any
        # a call whose numeric result only native arithmetic reads: an operand of a binary
        # operator or augmented assignment whose other operand is a proven scalar
        # (scalar_read_value). Its callee then hands back no object (gen_call_fn's quietret)
        self.idquiet: Node | None = None
        # while an async for evaluates its iterable: that call node, which alone may call an async
        # generator function, the loop owning the object it makes (coroutines.gen_async_for)
        self.agenfor: Node | None = None
        # while return x or o.x's value compiles, of a field, global or cell x, in a function that
        # returns a number with its identity: the reads of x snapshot its object only where the
        # caller takes it (dyn_id_read)
        self.iddefer = False
        # the type the frontend decided for each slot or value it first typed with a placeholder,
        # by the slot's register or the value's name: an empty container's local and a [None]
        # list's (Gen.refine), a first None's (Gen.none_resolve), a template's empty result where
        # a call takes it (Gen.typed_empty). Gen.settle gives them, and the values that flow
        # from them, those types
        self.decided: dict[str, str] = {}
        self.settle = False  # it decided one of those, or a hole's (Gen.decide_hole): Gen.settle runs
        # the values and module globals whose type the frontend decided after ops of this function
        # read them at a placeholder: a hole's op (Gen.decide_hole), a global that only an empty
        # container or None had given a type (gen_mem_load, gen_mem_store)
        self.closed: dict[str, bool] = {}
        self.reopened = False  # and once the program is built, as another function decided one (Gen.reopen)
        # StopIteration.value, in a try statement whose shape lets it be read (coroutines.stop_pattern):
        # while its body compiles, the coroutine variable whose send(None)s keep what the coroutine
        # returns as it finishes, in a slot of this function (its register, "none" for None) of a
        # type (stoptype, "?" where they differ); while its except clause compiles, the name that
        # clause binds, whose .value reads the slot (Gen.stop_read); stopid, a number's identity box
        # (utils.return_identity), beside it
        self.stopname = ""
        self.stopslot = ""
        self.stopid = ""
        self.stoptype = ""
        self.stopvar = ""
        # A closure's: the variables it takes whose narrowing its yield voids, and those whose
        # narrowing a call voids, as its Closure.rebound and resumed have them (specs.py's STALE).
        # Set where its body starts, from its record and syntax alone: dry() may retain them
        self.cellyield: dict[str, bool] = {}
        self.cellcall: dict[str, bool] = {}
        # and the reads of those variables in its body with what reads each (analysis.py's
        # stale_contexts), which decides how a read whose test is stale goes: from its syntax alone
        self.stalenodes: list[Node] = []
        self.stalemodes: list[str] = []
        # the "is bound" flags of the variables that a del unbinds and that a stored generator
        # expression reads late (generators.py's late_read): each in its cell's word after the
        # value and its box (cell_flag_word), as the address of a bool, the function's own (the
        # variable's lflag) or, in the generator's closure, the one its reads test (Gen.read)
        self.delflags: dict[str, str] = {}


class FnInfo:
    def __init__(self, name: str, ll: str, node: Node, cls: str):
        self.name = name
        self.ll = ll
        self.node = node
        self.cls = cls
        self.scalar_args = False  # closed body permits eliding unreturned parameter boxes
        self.scalar_only = False  # numeric_proof: no identity observations except returned aliases
        self.idnames: dict[str, bool] = {}  # numeric locals/parameters whose objects can leave
        self.params: list[str] = []
        self.ptypes: list[str] = []
        self.storage_callable = ""  # an adapter's whole Callable signature, or its result-inference key; layout requirements rebuild the entire callable type
        self.defaults: list[Node] = []
        self.dglob: list[str] = []  # global holding a default evaluated at def time, or ""
        self.uflags: dict[str, bool] = {}  # locals some read may find unassigned
        self.inert: dict[str, str] = {}  # how its code reads each variable (analysis.inert_table), for Gen.never_filled
        self.inertkey = "-"  # the builtins unbound where inert was made (never_filled's calls), "-" before then
        self.rguess = ""  # what an earlier pass guessed this instance returns (templates.recursion_candidate): each return must give it
        self.ret = "None"  # "" while a template's function is being compiled, before its first return
        self.mod = ""  # the dotted name of its module ("" for the main program)
        self.npos = -1  # how many parameters may be passed by position (-1: all; the rest are keyword-only)
        self.posonly = 0  # how many may only be passed by position
        # templates: a module-level function with an unannotated parameter, compiled per call for
        # the argument types (ptypes "" where unannotated) into the functions in insts
        self.generic = False
        self.void_default = False  # newly inferred concrete signature: recursion may retain its old None contract
        self.insts: dict[str, FnInfo] = {}
        self.dtypes: list[str] = []  # the type of each default value evaluated at def time
        self.sentinels: dict[str, str] = {}  # a parameter p: T = S of a module's sentinel S = object(): S, by parameter (declare_fn)
        self.sentann: dict[str, str] = {}  # and T, the type that a given argument takes
        self.seqs: list[str] = []  # the parameters annotated Sequence[T], or that | None: each takes a tuple of T's as it is (seq_parameter)
        self.bad = ""  # why a template cannot be compiled (it is an error only if a call needs it)
        self.infer = False  # a template's function: its first return statement decides its return type
        self.rctx = ""  # a caller's result context, only for fresh return displays and forwarding calls
        self.rsoft = False  # a comparison hint retains the original result-inference policy
        self.rlocals: list[str] = []  # proven straight-line aliases forwarding a fresh result
        self.noret = False  # a template's function that has no return and cannot end (it raises, or loops)
        self.inst = False  # a template's function, compiled for one list of argument types
        self.cmprebind = ""  # native reference union for a comparison operand rebound across control flow
        self.cmpops = False  # isolated comparison helpers raise guaranteed builtin TypeErrors at runtime
        self.unchecked = False  # runtime mode's @_rt.unchecked: + - * are C's signed ones (no overflow check) and << >> take their count modulo 64
        self.cold = False  # runtime mode's @_rt.cold: a slow path, which LLVM keeps out of its callers (noinline cold)
        self.inlining = ""  # runtime mode's @_rt.noinline (a call of its own, as runtime.c's LOOKUP entry points) or @_rt.inline (alwaysinline: each caller's copy takes its constant arguments)
        self.cmptypes: dict[str, str] = {}  # guarded comparison missing-read layouts, inherited by isolated helper specializations
        self.cmpfields = ""  # a structural comparison adapter's canonical field types; missing reads raise at their source position
        self.ikey = ""  # (an instance: its key in its template's insts, which joins' keys name it by: Gen.fnkey)
        self.lastikey = ""  # (a template: the key of the instance its last call compiled to)
        # an instance of a template whose literal arguments choose its result (Gen.selectors): the
        # literal argument of each selector its call gave one, which decides its tests of it
        # (Gen.selector_const); the parameter of the calling instance its call passed for a
        # selector instead (forwarding), that caller's template's key (Gen.selector_args) and
        # the calling instance itself, whose own call a failure follows further (selector_fail)
        self.lits: dict[str, Node] = {}
        self.selfwd: dict[str, str] = {}
        self.selfrom = ""
        self.selcaller: FnInfo | None = None
        # a template that returns its own TypeVar (def accept(self, v: Visitor[T]) -> T): that
        # TypeVar, and the parameters whose annotation G[..., T, ...] names it (their indexes, G,
        # and T's position), which an argument of a class deriving from G[X, ...] binds (tv_bound)
        self.tvret = ""
        self.tvbparams: list[int] = []
        self.tvbclass: list[str] = []
        self.tvbpos: list[int] = []
        # a method of a generic class G that returns G's own type variable (class Query(Visitor[T]):
        # def query(self, xs) -> T): G, and that variable's position among G's, which a receiver
        # whose class derives from G[..., X, ...] binds where a recursive call needs the return
        # type before a return statement gives it (tv_self)
        self.tvself = ""
        self.tvselfpos = 0
        # Original generic annotations remain inference hints for ordinary calls. A local
        # annotation or an otherwise-unbound stored Callable may ask for their lexical
        # bindings. The instance owns them; a closure retains its defining instance.
        self.tvnames: list[str] = []
        self.tvparams: list[Node] = []
        self.tvresult = Node("noann", "", node.line)
        self.tvars: dict[str, str] = {}
        self.tvouter: FnInfo | None = None
        self.vararg = -1  # the index of a template's *args parameter (a tuple of the extra arguments), or -1
        self.varelem = ""  # its annotation (the type of each extra argument), or ""
        self.kwarg = -1  # the position of its **kwargs parameter, which a template's call gives a record of the extra keyword arguments (kw[...])
        self.kwelem = ""  # its annotation (the type of each extra keyword argument), or ""
        self.vartup = ""  # *args: *Ts, of a specialization of a generic class: the tuple type args is (each call passes its items)
        self.stk = -1  # 1: a call may make its *args tuple in the caller's frame (Gen.stack_ok); -1 not yet known
        self.stknames: dict[str, bool] = {}  # then *args and the locals assigned it, which may hold that tuple
        self.keyread = -1  # 1: it only reads its index key (Gen.key_read): o[i, j] may make that tuple in its frame; -1 not yet known
        self.export = False  # runtime mode: a pys_* function defined under its C name, for runtime.c and programs
        self.extern = False  # runtime mode: a function whose body is `...`, declared under its C name and defined in C
        self.lib = ""  # @ffi.extern's library ("" the process's own)
        self.csym = ""  # and its C symbol
        self.pyexport = False  # @ffi.export: a function an extension module (pystachy ext) gives CPython
        self.iters = False  # an __iter__ that returns an Iterator[T]: ret is the list[T] it steps through (see iter_ret)
        self.synthetic = False  # a dataclass's method that the compiler writes (Gen.synth), not the program
        self.deco = ""  # a method's @staticmethod or @classmethod (whose cls names the class), or "": it takes self
        self.nullable_self = False  # explicit C.m(o, ...): o may be None; checks belong to the body
        self.prop = False  # a @property getter: an attribute read calls this instance method
        # a property's @name.setter or @name.deleter ("setter", "deleter"; its methods key is
        # name.setter): an assignment or del of the attribute calls it; accof: what the decorator
        # names the property by, name or Base.name
        self.acc = ""
        self.accof = ""
        self.clsuse = False  # a class method that uses cls, which names the class that defines it (see cls_bound)
        self.orig = node  # and then its immutable def before cls was renamed (shared by inherited methods)
        self.pending = False  # inherited class method: node shares orig's body until materialize()
        # an inherited class method's copy for a class under a class template (inherit): the
        # template that defines the method, which cls named in it before those classes had copies
        # of their own. Its calls through an object are accepted as they were then (cls_bound)
        self.clsdef = ""
        # a template's function: the parameters whose arguments are objects known not to be None
        # (a new object, self), which its isinstance(), hasattr() and "is None" tests read as such
        self.nnp: dict[str, bool] = {}
        # a comparison method (__eq__, __lt__, ...) that returns NotImplemented (Gen.decline): mayd
        # is whether its body may (-1 not read yet, see may_decline), declines whether compiled
        # code of it does, and plain where a call that takes its result as it is was compiled
        self.mayd = -1
        self.declines = False
        self.plain = ""
        # the parameters annotated Callable[[A, B], C] with C a class template: an argument that is
        # a function is that Callable of the specialization it returns (see pat_arg)
        self.pats: dict[int, Node] = {}
        self.anys: list[str] = []  # the parameters annotated typing.Any, "" its return: left unannotated (see declare_fn)
        self.clo = -1  # a closure's function (a def or lambda inside a function): its Gen.closures position
        self.joins: dict[int, str] = {}  # an exception class's __init__: its parameters without annotations, each with the hint that its constructions' types join in (Gen.exc_join_call)
        self.joinwhy: dict[int, str] = {}  # and of those no hint gives a type yet, the error a pass without one gives, as "line|message" (Gen.exc_unjoined)
        # a generator function (a def whose own body yields): a call makes a generator object, an
        # LLVM coroutine handle of type gen[Y] (ret; "" while a template's first yield decides Y),
        # and runs none of the body (docs/internals.md#generators)
        self.gen = False
        self.gret = ""  # its return value's type (return v, which yield from gives): "" until a return decides it
        self.gretinfer = False  # no return-value annotation, or Any in Generator[Y, S, R]'s R
        self.gsend = "None"  # what send() sends it (Generator[Y, S, R]'s S): its yields' values are S | None
        self.gclose = False  # closing it while it is suspended may run its code: a yield in try, with or yield from
        self.gwith = False  # a yield inside a with block: its unwind actions are set aside while it is suspended
        self.gtry = False  # a try statement: the exception being handled is its resumer's while it is suspended
        # a generator expression's (Gen.genexp_value) whose first iterable is a generator that only it
        # holds, which this function made: its loop over that iterable (.0) owns it
        self.gfirst: FnInfo | None = None
        # an async def (gen too, since its code is a generator's): a call makes a coroutine object of
        # type coro[None,None,R] (ret), R its return annotation or what its returns return (gret)
        # (coroutines.py, docs/internals.md#coroutines)
        self.aio = False
        # an async def whose body yields (aio and gen too): an async generator function, whose calls
        # only an async for (or an asynchronous comprehension) takes, the one that iterates the
        # object it makes; its type coro[Y,None,None] (ret) names what it yields
        # (coroutines.agen_declare)
        self.agen = False


class Closure:
    # a def or lambda inside a function, as one function (an instance) compiles it (Gen.closure). Its
    # value, of type fn[c:<position in Gen.closures>:<qualified name>], points to an env: the cells of
    # the variables it takes from the functions around it, which they keep those variables in, then
    # the default values that are no constants, evaluated where it is defined
    def __init__(self, f: FnInfo, name: str, qual: str):
        self.f = f  # its function: a template whose first parameter (.env) is the env
        self.name = name  # its __name__: the def's name, or <lambda>
        self.qual = qual  # its __qualname__: outer.<locals>.name
        # the __name__ and __qualname__ that functools.wraps() gives it ("": its own), or why
        # they are not known as Pystachy compiles (wunknown), where reading them is an error;
        # name and qual stay its code's, which messages and its closures' names show
        self.wname = ""
        self.wqual = ""
        self.wunknown = ""
        self.t = ""  # its type
        self.caps: list[str] = []  # the variables it takes, in the env's order
        self.ctypes: list[str] = []  # their types ("None": a parameter whose argument is None, held by no cell)
        self.defs: list[int] = []  # the parameters whose defaults the env holds after the cells
        # a lambda's: the names an import of the function around it binds in a try statement that it
        # reads (lambda_flags), whose flags' cells the env holds after the defaults
        self.iflags: list[str] = []
        # the variables it takes that a closure assigns (nonlocal), which a test does not narrow: a
        # call may change them
        self.nlw: dict[str, bool] = {}
        # the variables it takes that the function owning them may bind again once it is made
        # (analysis.py's rebound_after), and of those, the ones whose owner is a generator, which
        # a call made in it may resume: what its test of one narrows does not outlast its yield,
        # nor, for the second, its call (FnBuild.cellyield and cellcall, specs.py's STALE)
        self.rebound: dict[str, bool] = {}
        self.resumed: dict[str, bool] = {}
        # a stored generator expression's: the variables it takes that it reads once, as it
        # starts, into slots of its own (no code binds them again once it may run: genexp_value)
        self.once: dict[str, bool] = {}
        # and those it reads late, each with the key of the fact that had the function it is
        # made in keep the variable in a cell (LATE)
        self.late: dict[str, str] = {}
        # of those, the ones that a test narrowed where the expression is written, each with
        # the type the test narrowed it to: stale from the start, as one whose own test a yield
        # made stale is (specs.py's STALE), since the function may have bound it again
        self.seed: dict[str, str] = {}
        # and the ones that a del in the function unbinds, whose cell holds an "is bound" flag,
        # which each read tests (FnBuild.delflags)
        self.dflags: dict[str, bool] = {}


class ClassInfo:
    def __init__(self, name: str, node: Node):
        self.name = name
        self.node = node
        self.fields: list[str] = []
        self.fields_ready = False  # declare_fields prepared this declaration; specializations copy its fields
        self.fields_preparing = False  # recursive class-attribute annotations retain their provisional path
        self.init_only = False  # only constructor code specializes; annotated fields keep one class layout
        self.fpos: dict[str, int] = {}  # field -> its index in fields (and in the struct)
        self.ftypes: dict[str, str] = {}
        self.fdefault: dict[str, Node] = {}
        self.fnone: dict[str, Node] = {}  # field -> the value of __init__ that gave it its first value, None (Gen.none_field)
        self.fguess: dict[str, bool] = {}  # the fields whose type __init__'s values gave them (not annotations: Gen.join_hint)
        self.fdeferred: dict[str, Node] = {}  # field -> the value of __init__ whose syntax shows no type: its first compiled store types it (FIELDVAR: Gen.deferred_field_store)
        self.flate: dict[str, str] = {}  # the fields a method other than __init__ assigns first: "" until a store of one is compiled, "s" then, else where a reflection read it as absent (Gen.late_fields)
        self.setscans: dict[str, bool] = {}  # the properties whose setters scan_fields has scanned for these fields: a chained target of one is not scanned again
        self.fann: dict[str, bool] = {}  # the fields annotated float, int or str, which hold an int or an enum member too once given one (unions.ann_takes)
        self.slots: list[str] = []  # literal __slots__, including inherited slots
        self.slotlimit = False  # every ordinary base and this class omit an instance dict
        self.fglob: dict[str, str] = {}
        self.fextra: dict[str, bool] = {}  # statically reserved comparison writes, absent until assigned
        self.fflag: dict[str, int] = {}  # field -> index of its "is assigned" flag in the struct
        self.fbox: dict[str, int] = {}  # numeric field -> its companion identity-box index
        self.nbox = 0  # own companion boxes after the assignment flags
        self.fsure: dict[str, bool] = {}  # the flagged fields that no read finds unassigned (hasattr tests them)
        self.funset: dict[str, bool] = {}  # the fields an object of exactly this class may be read without (fl_fields)
        self.methods: dict[str, FnInfo] = {}
        self.aliases: dict[str, str] = {}  # name = m of its body that method_alias made another name of method m: name -> m
        self.nested: dict[str, str] = {}  # the nested class templates its body binds, which no class attribute holds (no class object of one is a value): name -> class (program.nested_templates)
        self.mod = ""
        self.bad = ""  # why a class of an imported module cannot be compiled: an error where it is used
        self.hook = ""  # the same for a special method Pystachy never calls (UNCALLED): its class statement compiles
        self.excluded = False  # bad_class: it has no objects, and dispatch on a base's class tag leaves it out
        self.kwonly = False  # @dataclass(kw_only=True): its __init__ takes the fields by keyword only
        self.dcopts: dict[str, bool] = {}  # @dataclass(...)'s other options that differ from their defaults (frozen, order, no-eq, ...: dc_args)
        # dataclasses.field(...)'s options of each field that differ from their defaults
        # (no-init, no-repr, no-compare, kw_only), and the default_factory of those that have one
        self.fopts: dict[str, dict[str, bool]] = {}
        self.factory: dict[str, Node] = {}
        # its single base (a class of the program or a builtin exception class), and the
        # builtin exception class it derives from through it ("" for an ordinary class)
        self.base = ""
        # its fieldless secondary bases: those of its primary chain, then its own, in the order
        # CPython's method resolution order takes them
        self.roles: list[str] = []
        self.isrole = False  # some class names this root as its secondary base
        self.isiface = False  # ... and it is no trait of that class: an object typed by it may have that class's layout (role_field)
        self.overlaps: list[str] = []  # unrelated bases with a common concrete subclass
        self.exc = ""
        self.excsecond = ""  # additional builtin exception ancestry; no fields or methods
        self.tag = 0  # ordinary inheritance: the object's concrete class; zero outside a hierarchy
        self.nflag = 0  # the "is assigned" flags at the end of its struct (its own fields')
        self.leak = False  # its __init__ lets self escape before it ends
        self.flowed = False  # fl_fields has decided its flags
        # a class template (an __init__ parameter without an annotation): its specializations,
        # named by the types its fields get (see specialize); a specialization: its template
        self.specs: dict[str, str] = {}
        self.nspec = 0  # (the names it has given: one each, also to those found to be one already made)
        self.origin = ""
        self.speckey = ""  # (a specialization: the types of the call that made it, see Gen.stable)
        # Constructor recipe for replaying a template object used as a factory
        # argument before the next pass compiles dispatch on that factory's base.
        self.specargs: list[str] = []
        self.specgiven: dict[str, str] = {}
        self.specnamed = False
        # a specialization whose __init__ makes the empty list or dict that the call gave a
        # parameter (fresh_param): those parameters, and the kind of display, "list" or "dict"
        self.fresh: dict[str, str] = {}
        # a specialization of a generic class (Gen.tparams): the types its type variables are bound
        # to, by the call that made it (Gen.bind); a TypeVarTuple's is a tuple type of its types
        self.tvars: dict[str, str] = {}
        # a specialization of a class that specializes on literal arguments (Gen.literal_class):
        # its __init__'s parameters given literals, and its fields that hold constants, as the
        # literal nodes of their values (see Gen.const_of)
        self.lits: dict[str, Node] = {}
        self.fconst: dict[str, Node] = {}


def names(n: Node, name: str) -> bool:
    # does name appear in class-body statement n as any node's name or text (a read, a binding, an
    # attribute, a string), outside the bodies of the functions it defines, which run elsewhere
    if n.kind == "lambda":
        return False
    if n.kind == "def":
        return n.s == name or len([n.kids[i] for i in range(len(n.kids)) if i != 2 and names(n.kids[i], name)]) > 0
    return n.s == name or len([k for k in n.kids if names(k, name)]) > 0


def plain_alias(st: Node, name: str) -> bool:
    # is statement st x = name, binding another name x to what name holds
    return st.kind == "assign" and len(st.kids) == 2 and st.kids[0].kind == "name" and st.kids[0].s != name and st.kids[1].kind == "name" and st.kids[1].s == name


# names a class body binds that CPython does not keep as given where it makes the class: it wraps
# a function bound to __init_subclass__ or __class_getitem__ in classmethod() (and to __new__ in
# staticmethod()), the class body's own code stores __static_attributes__ last, and type() raises
# TypeError for a function bound to __qualname__ or __classcell__. No method_alias() binds them
CLASS_MADE_NAMES = ["__init_subclass__", "__class_getitem__", "__new__", "__static_attributes__", "__qualname__", "__classcell__"]


def method_alias(ci: ClassInfo, body: list[Node], d: Node) -> bool:
    # statement d of class ci's body is name = m, after def m there: CPython binds the function
    # object m to name too (__rmul__ = __mul__), so name is another name of method m. Only of an
    # instance method that is no property, accessor, __init__ or __new__, to a name the body has
    # not bound yet and that no __slots__ of it lists (CPython's ValueError where it creates the
    # class); else a class attribute, as before. Where a statement between def m and d names m
    # other than as another such alias, one before d names name (name = 42 there, a field the
    # class would keep), or one after d names name other than as the source of one, it may bind
    # it (m = 42; name = m): not an alias either
    if d.kind != "assign" or len(d.kids) != 2 or d.kids[0].kind != "name" or d.kids[1].kind != "name":
        return False
    name = d.kids[0].s
    src = d.kids[1].s
    m = ci.methods.get(src, None)
    if m is None or m.cls != ci.name or m.deco != "" or m.prop or m.acc != "" or m.name == "__init__" or m.name == "__new__":
        return False
    if name in ci.methods or (name.startswith("__") and not name.endswith("__")) or name in CLASS_MADE_NAMES:
        return False
    at = -1
    end = -1
    for i in range(len(body)):
        if body[i] is d:
            end = i
        elif end < 0 and body[i].kind == "def" and body[i].s == src:
            at = i
    if at < 0 or end < 0:
        return False
    for i in range(at + 1, end):
        if names(body[i], src) and not plain_alias(body[i], src):
            return False
    for i in range(end):
        if names(body[i], name):
            return False
    for i in range(end + 1, len(body)):
        if names(body[i], name) and not plain_alias(body[i], name):
            return False
    for st in body:
        if st.kind in ["assign", "annassign"] and st.kids[0].kind == "name" and st.kids[0].s == "__slots__":
            v = st.kids[-1]
            if len([n for n in ([v] if v.kind == "str" else v.kids if v.kind in ["tuple", "list"] else []) if n.kind == "str" and n.s == name]) > 0:
                return False
    return True
