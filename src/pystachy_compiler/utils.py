"""Utils component of the self-hosting Pystachy compiler."""
from __future__ import annotations
import gc
import os
import sys
import time
from src.pystachy_compiler.diagnostics import FILES, LINES, dynamic_program, fail, int_program, where
from src.pystachy_compiler.ir import Ins
from src.pystachy_compiler.symbols import ClassInfo, Closure, FnInfo
from src.pystachy_compiler.llvm_abi import llvm_decl
from src.pystachy_compiler.names import own_name, short
from src.pystachy_compiler.specs import (
    BIG,
    BIGLL,
    BIGOPT,
    CODECS,
    COMPLEXC,
    CONTAINER_STORES,
    EMPTYFS,
    FSETMETHODS,
    FX,
    FXALL,
    FXBIT,
    GENSLOTS,
    GENSLOTSB,
    GENSLOTSX,
    INERT,
    LIST_READS,
    LIST_WRITES,
    METHODS,
    NONE_ITEM,
    NONEVAR,
    OBJECTC,
    OPTS,
    OPAQUE,
    RUNTIME,
    SETMETHODS,
    SPECIAL,
    SPECSHOW,
    STALE,
    RTPTR,
    RTRECORDS,
    RTSYM,
    builtin_standin,
)
from src.pystachy_compiler.syntax import LEAVES, NOKIDS, Node, has_kind, put_s


def generator_identity(t: str, tracking: bool) -> bool:
    # Numeric yield channels with a nullable object-identity companion. Optional
    # numbers keep their nullable representation box separately from identity.
    return tracking and t in ["int", "float", "opt[int]", "opt[float]"]


def return_identity(t: str, tracking: bool) -> bool:
    # A number that a generator or coroutine returns (its R; a promoting int's BIG as int) keeps
    # its object's identity box in the same companion word, after the promise's words: gen.ret
    # stores it once the frame is cleared, and the reader of the value (gen_returned) takes it
    return generator_identity("int" if t == BIG else t, tracking)


def promise_identity(f: FnInfo, tracking: bool) -> bool:
    # does generator or coroutine function f's promise end with that word: it yields or returns
    # a number. A consumer that knows only gen[Y] (no R) clears it where Y is a number
    r = targs(f.ret)[2] if f.ret.startswith("coro[") else f.gret
    return generator_identity(targs(f.ret)[0], tracking) or return_identity(r, tracking)


def generator_slots(protocol: bool, promoting: bool, identity: bool) -> int:
    # The identity word follows the existing promise, so ordinary frames keep
    # their old extent. The whole frame comes from scanned coroutine storage.
    base = GENSLOTSB if promoting else GENSLOTSX if protocol else GENSLOTS
    return base + (1 if identity else 0)


def safepoint() -> None:
    # A point where the compiler built as Wasm may collect: its runtime collects nowhere else
    # (wasm/build.sh compiler-wasm), so wasm/spill_roots.py keeps frames only on the calls that
    # can reach one. Between statements, after each module's parse, for each function the
    # optimizing and exception passes finish, and for each function and each phase of one that
    # the Wasm backend converts or emits: speculative compiling (dry) keeps what it restores
    # reachable. Natively a collection if one is due, which allocation has already started;
    # CPython runs none
    if sys.implementation.name == "pystachy":
        gc._safepoint()  # type: ignore[attr-defined]  # (lib/_pystachy_gc.py's: CPython's gc has none)


def timing_start() -> float:
    # Disabled timing reads no clock. A negative sentinel also permits clock zero.
    return time.perf_counter() if os.getenv("PYSTACHY_TIMING", "") == "1" else -1.0


def timing_end(name: str, started: float) -> None:
    if started >= 0.0:
        elapsed = time.perf_counter() - started
        print(f"pystachy-timing\t{name}\t{elapsed:.9f}", file=sys.stderr)


class PhaseTimes:
    # PYSTACHY_TIMING=1: seconds per named phase, summed over its intervals, which report() prints as
    # stage records in the order the phases first ended. safepoint(name) runs a safe point and adds
    # its time to phase name, and an interval leaves out the safe points within it: in the compiler
    # built as Wasm, where collections happen at safe points alone, that separates collecting from
    # the rest. Disabled, it reads no clock
    def __init__(self) -> None:
        self.on = os.getenv("PYSTACHY_TIMING", "") == "1"
        self.names: list[str] = []
        self.seconds: list[float] = []
        self.index: dict[str, int] = {}
        self.paused = 0.0               # the seconds of every safe point so far
        self.marks: list[float] = []    # paused, as each open interval started

    def add(self, name: str, seconds: float) -> None:
        k = self.index.get(name, -1)
        if k < 0:
            k = len(self.names)
            self.index[name] = k
            self.names.append(name)
            self.seconds.append(0.0)
        self.seconds[k] += seconds

    def start(self) -> float:
        if not self.on:
            return -1.0
        self.marks.append(self.paused)
        return time.perf_counter()

    def end(self, name: str, started: float) -> None:
        # (intervals nest: each end closes the latest start)
        if started >= 0.0:
            self.add(name, time.perf_counter() - started - (self.paused - self.marks.pop()))

    def safepoint(self, name: str) -> None:
        if self.on:
            started = time.perf_counter()
            safepoint()
            spent = time.perf_counter() - started
            self.paused += spent
            self.add(name, spent)
        else:
            safepoint()

    def report(self) -> None:
        for k in range(len(self.names)):
            print(f"pystachy-timing\t{self.names[k]}\t{self.seconds[k]:.9f}", file=sys.stderr)


def lib_source(line: int, libdir: str, filename: str) -> bool:
    # Private library behavior belongs to the shipped file, not a user module
    # with the same import name. Loader strips a leading ./ from recorded paths.
    path = libdir + "/" + filename
    return libdir != "" and FILES[line // LINES] == (path[2:] if path.startswith("./") else path)


def lib_file(line: int, libdir: str) -> bool:
    # is line in a file of Pystachy's own lib/, any of its modules (as lib_source)
    lib = libdir[2:] if libdir.startswith("./") else libdir
    return lib != "" and FILES[line // LINES].startswith(lib + "/")


def lib_standin(fname: str, funcs: dict[str, FnInfo], libdir: str) -> bool:
    # is the function of qualified name fname one of lib/'s that stands in for one CPython never
    # binds to an object it is read through (specs.builtin_standin): a program's own module of that
    # name (its heapq.py, found before lib/'s) defines Python functions, which bind as in CPython
    return builtin_standin(fname) and (fname not in funcs or lib_file(funcs[fname].node.line, libdir))


def opaque_class(ci: ClassInfo, libdir: str) -> bool:
    return ci.mod in OPAQUE or (ci.mod == "mpz" and lib_source(ci.node.line, libdir, "mpz.py"))


def codec(e: str) -> int:
    # 1 UTF-8, 2 Latin-1, 0 another (runtime.c's codec()): the name normalized is an alias, or one
    # with "." read as "_", or the codec's module name
    n = normcodec(e)
    if n.find(".") >= 0:
        return CODECS.get(n.replace(".", "_"), 0)
    return 1 if n == "utf_8" else 2 if n == "latin_1" else CODECS.get(n, 0)


def normcodec(e: str) -> str:
    # an encoding's name normalized as CPython's codec lookup does: lowercase, and a run of
    # characters other than ASCII letters, digits and "." is one "_" between them
    n = ""
    punct = False
    for c in e:
        if c >= "A" and c <= "Z":
            n += "_" if punct and n != "" else ""
            n += c.lower()
            punct = False
        elif (c >= "a" and c <= "z") or (c >= "0" and c <= "9") or c == ".":
            n += "_" if punct and n != "" else ""
            n += c
            punct = False
        else:
            punct = True
    return n
# the most positional arguments a builtin takes: more are a compile error (a TypeError in CPython)
def lt(t: str) -> str:
    if t == "int":
        return "i64"
    if t == "float":
        return "double"
    if t == "bool":
        return "i1"
    if t == "%byte":
        return "i8"
    if t == "%i32":
        return "i32"
    if t == "%i128":
        return "i128"  # (the wide products and dividends of runtime.py's mul_hi and urem_wide)
    if t == "None":
        return "void"
    if t == "%slot" or t.startswith("*"):
        return "i64"  # (a packed slot *T, the eight-byte word that holds a T, or %slot, opaque bits)
    if t == "int+":
        return BIGLL  # (a promoting int: its 64-bit value, and its Mpz or null, bigints.py)
    return "ptr"


def rtt(t: str) -> str:
    return "i64" if t == "bool" else lt(t)


def rtll(t: str) -> str:
    # the LLVM type of a type of a RUNTIME signature
    if t.startswith("*"):
        return "i64"
    if t == "S" or t == "#":
        return "ptr"
    if t == "%ovf":
        return "{i64, i1}"
    if t == "%byte":
        return "i8"  # (memset's fill value: the IR's byte)
    if t.startswith("%"):
        return t[1:]
    return rtt(t)


def rtsig(k: str) -> list[str]:
    # the result and parameter types of runtime function k, as RUNTIME spells them
    e = RUNTIME[k]
    c = e.find(":")
    return [e[:c]] + targs("f[" + e[c + 1 : e.find("|")] + "]")  # (a parameter's type may hold commas: dict[T,V])


def rtsym(k: str) -> str:
    s = RUNTIME[k][RUNTIME[k].rfind("|") + 1 :]
    return s if s != "" else "pys_" + k.replace(".", "_")


# the type variables of RUNTIME's signatures: S, the receiver a function works on; T, K and V, the
# element, key and value types of what it holds; U, a second value's type, which need not be T's
# (a comparison's operands); and R, a result's type that its call gives (gen_rt's t: a union's box)
RT_VARS: list[str] = ["T", "K", "V", "S", "U", "R"]


def rt_mark(c: str) -> bool:
    # c parts the names of a type: a bracket, a comma, a slot or an address mark
    return c == "[" or c == "]" or c == "," or c == "*" or c == "&" or c == ":"


def rt_var_at(t: str, j: int) -> bool:
    # is the name at t[j] one of RT_VARS: that letter alone between marks of type t. (A test in
    # place, where a list of t's names was made for each question: the compiler asks it of every
    # runtime op it instantiates, #1181)
    c = t[j]
    if c != "T" and c != "K" and c != "V" and c != "S" and c != "U" and c != "R":
        return False
    return (j == 0 or rt_mark(t[j - 1])) and (j + 1 == len(t) or rt_mark(t[j + 1]))


def rt_generic(t: str) -> bool:
    # does type t name a runtime type variable (RT_VARS)
    if "T" not in t and "K" not in t and "V" not in t and "S" not in t and "U" not in t and "R" not in t:
        return False
    for j in range(len(t)):
        if rt_var_at(t, j):
            return True
    return False


def rt_operand_order(sig: list[str]) -> list[int]:
    # the positions of a runtime signature's operands (1 on) in the order that binds their
    # variables: the receiver (S) last, as it binds what the others leave (rt_receiver)
    order: list[int] = []
    for j in range(1, len(sig)):
        if sig[j] != "S":
            order.append(j)
    for j in range(1, len(sig)):
        if sig[j] == "S":
            order.append(j)
    return order


def rt_receiver(s: str, bound: dict[str, str]) -> None:
    # Bind T, K and V, where no operand did, to what a receiver of type s (S) holds: a list's or a
    # set's items, a dict's keys and values (those of an optional receiver's value). An operand's
    # own type may differ from it (a value that a search compares with the items, a key that
    # equals one): a result whose variable only the receiver binds has its type.
    r = unopt(s)
    xs = targs(r) if r.endswith("]") else []
    names: list[str] = []
    if (r.startswith("list[") or is_set(r)) and len(xs) == 1:
        names = ["T"]
    elif r.startswith("dict[") and len(xs) == 2:
        names = ["K", "V"]
    for j in range(len(names)):
        if names[j] not in bound and xs[j] != "?":
            bound[names[j]] = xs[j]


def rt_bind(sig: str, t: str, bound: dict[str, str], strict: bool) -> bool:
    # Bind the type variables of a runtime signature's type sig (RT_VARS) so that sig names type t:
    # whether t is an instance of sig. A variable takes the type its first position gives it, and
    # S also binds what its receiver holds, where nothing did (rt_receiver: the receiver's last). A
    # type that claims none (%slot for a packed slot, %ptr for a reference) or an empty
    # container's placeholder (?) binds nothing.
    # Where a later position gives a variable another type: strict, t is no instance; else (when
    # Gen.instantiate types an op) the variable keeps its type, which the position's value is
    # then read as by a view (specs.TYPE_VIEWS), but a placeholder's gives way to a concrete one.
    if sig == t:
        return True
    if sig in RT_VARS:
        if t == "%ptr" or t == "?" or t == "":
            return True
        if sig not in bound:
            bound[sig] = t
            if sig == "S":
                rt_receiver(t, bound)
            return True
        a = bound[sig]
        if a == t or "?" in t:
            return True
        if "?" in a:
            if not strict:
                bound[sig] = t
            return True
        return not strict
    if sig.startswith("*"):
        if t == "%slot":
            return True
        if t.startswith("*"):
            return rt_bind(sig[1:], t[1:], bound, strict)
        # (an int read as a packed slot holds the int: specs.TYPE_VIEWS' int slot)
        return not strict and t == "int" and rt_bind(sig[1:], "int", bound, strict)
    h = sig.find("[")
    if h <= 0 or not sig.endswith("]") or not rt_generic(sig):
        return False
    if t == "%ptr":
        return True
    if not t.startswith(sig[: h + 1]) or not t.endswith("]"):
        return False
    xs = targs(sig)
    ys = targs(t)
    if len(xs) != len(ys):
        return False
    ok = True
    for j in range(len(xs)):
        if not rt_bind(xs[j], ys[j], bound, strict):
            ok = False
    return ok


def rt_open(sig: str, bound: dict[str, str]) -> bool:
    # does runtime signature type sig name a type variable that bound does not bind
    for j in range(len(sig)):
        if rt_var_at(sig, j) and sig[j] not in bound:
            return True
    return False


def rt_subst(sig: str, bound: dict[str, str]) -> str:
    # runtime signature type sig with its bound type variables replaced by their types
    if not rt_generic(sig):
        return sig
    out = ""
    start = 0
    for j in range(len(sig) + 1):
        if j == len(sig) or sig[j] == "[" or sig[j] == "]" or sig[j] == "," or sig[j] == "*" or sig[j] == "&" or sig[j] == ":":
            w = sig[start:j]
            out += bound[w] if w in bound else w
            if j < len(sig):
                out += sig[j]
            start = j + 1
    return out


def rt_instance_error(i: Ins, sig: list[str]) -> str:
    # What makes rt op i's operand and result types no instance of its runtime function's
    # signature sig (rtsig), or "": with one type for each type variable (rt_bind, strict), each
    # is the signature's type with its variables replaced, or claims none (%slot, %ptr, ?); and a
    # type that names no variable is the signature's own. The operands bind in Gen.instantiate's
    # order (rt_operand_order) and the result last, so that what they bind checks it; the
    # receiver binds only what the other operands leave, so an item they write is not checked
    # against its items here (a list write's is: list_write_error).
    if len(i.a) != len(sig) - 1:
        return f"rt {i.s} has {len(i.a)} operands, but its signature {len(sig) - 1}"
    # (where each type is its signature's own, as most rt ops' are, each place below finds it so
    # and binds nothing: no table of variables is made, #1644)
    same = sig[0] == i.t
    for j in range(1, len(sig)):
        same = same and sig[j] == i.a[j - 1].t
    if same:
        return ""
    bound: dict[str, str] = {}
    # (rt_operand_order's order, without making its list: the verifier checks each rt op after
    # each pass, PYSTACHY_IRCHECK, and its allocations cost most under GC stress, #1644)
    for j in range(1, len(sig)):
        if sig[j] != "S":
            error = rt_place_error(i, sig, j, bound)
            if error != "":
                return error
    for j in range(1, len(sig)):
        if sig[j] == "S":
            error = rt_place_error(i, sig, j, bound)
            if error != "":
                return error
    return rt_place_error(i, sig, 0, bound)


def rt_place_error(i: Ins, sig: list[str], j: int, bound: dict[str, str]) -> str:
    # rt_instance_error's check of rt op i's result (j 0) or operand j - 1, which binds the
    # variables it can (bound); its place is named only in an error
    s = sig[j]
    t = i.t if j == 0 else i.a[j - 1].t
    if s == t:
        return ""
    if not rt_bind(s, t, bound, True):
        want = rt_subst(s, bound)
        return f"rt {i.s} {rt_place(j)} needs {'an instance of ' + want if rt_open(want, bound) else want}, got {t or 'no type'}"
    if t != "%slot" and t != "%ptr" and rtll(t) != rtll(s):
        return f"rt {i.s} {rt_place(j)} needs the LLVM type {rtll(s)} of {s}, got {t}"
    return ""


def rt_field(spec: str) -> list[str]:
    # a record's field "Record.field" as [record, index, "ptr" or "int"], or [] if there is none
    dot = spec.find(".")
    if dot < 0 or spec[:dot] not in RTRECORDS:
        return []
    fields = RTRECORDS[spec[:dot]].split()
    for j in range(len(fields)):
        if fields[j] == spec[dot + 1:] or fields[j] == spec[dot + 1:] + "*":
            return [spec[:dot], str(j), "ptr" if fields[j].endswith("*") else "int"]
    return []


def two_words(f: FnInfo, rtmode: bool) -> bool:
    # runtime mode's result of two words: a function of runtime.py that the runtime exports and whose
    # RUNTIME result is a promoting int (int+, an LLVM {i64, ptr}), declared as tuple[int, _rt.Ptr]. It
    # returns the two by value, as the C function it replaces returned its struct of them: its body
    # makes the tuple at each return (tupleret: lowering returns the slots), and runtime.py calls it
    # only to unpack them
    return rtmode and f.export and f.ret == "tuple[int," + RTPTR + "]" and f.ll[1:] in RTSYM and rtsig(RTSYM[f.ll[1:]])[0] == BIG


def rt_place(j: int) -> str:
    # where rt_instance_error found an rt op's type: its result (0) or an operand (1 on)
    return "result" if j == 0 else f"operand {j - 1}"


def rt_subset(k: str, ts: list[str]) -> str:
    # "" if a function with result and parameter types ts (as the subset spells them) has the types
    # of RUNTIME entry k, else the entry's, spelt for a message. A bool is an int there (the ABI
    # passes bools as i64); a type variable, a slot (*X), a descriptor (#) or an LLVM type (%X) is
    # checked by its LLVM type only (rt and Gen.function), and so is the receiver S but of a str
    # or file method
    sig = rtsig(k)
    ok = len(sig) == len(ts)
    out: list[str] = []
    for j in range(len(sig)):
        w = sig[j]
        if w == "S":
            w = k[: k.find(".")] if k.startswith("str.") or k.startswith("file.") else ""
        if w == "bool":
            w = "int"
        tok = ""
        for c in w + ",":
            if c == "[" or c == "]" or c == ",":
                if tok != "" and tok not in ("int", "float", "str", "None", "list", "dict", "tuple", "file"):
                    w = ""  # (a type variable, *X, # or %X)
                tok = ""
            else:
                tok += c
        out.append(typestr(w) if w != "" else "_")
        if w != "" and j < len(ts) and ts[j] != w and not (ts[j] == RTPTR and lt(w) == "ptr"):
            ok = False  # (a raw address stands for any reference: runtime.py reads the layout itself)
    return "" if ok else f"{out[0]}({', '.join(out[1:])})"


def runtime_decl(k: str) -> str:
    ps = rtsig(k)
    return llvm_decl(rtsym(k), [rtll(p) for p in ps])


# every effect letter but N (it is no summary's): U's, and a summary not computed yet
def fxmask(letters: str) -> int:
    # effect letters (FX) as bits (U: FXALL)
    m = 0
    for x in letters.split():
        if x == "U":
            return FXALL
        m |= FXBIT[x]
    return m


def fxs(m: int) -> str:
    # bits of effect letters as letters
    return " ".join([x for x in FX if m & FXBIT[x] != 0])


def optimizations() -> dict[str, bool]:
    # the optimizations to run (OPTS): every one but those PYSTACHY_OPT turns off ("-name",
    # comma-separated; "-all": every one), as name -> True
    on: dict[str, bool] = {}
    for o in OPTS:
        on[o] = True
    for w in os.getenv("PYSTACHY_OPT", "").split(","):
        w = w.strip()
        if w == "-all":
            on = {}
        elif w.startswith("-") and w[1:] in OPTS:
            if w[1:] in on:
                on.pop(w[1:])
        elif w != "":
            fail(f"PYSTACHY_OPT: no optimization {w} (it takes {', '.join(['-' + o for o in OPTS])} or -all, comma-separated)", 0)
    return on




class RtFn:
    # a runtime function, as its RUNTIME entry k gives it
    def __init__(self, k: str):
        e = RUNTIME[k]
        fx = e[e.find("|") + 1 : e.rfind("|")]
        self.sym = rtsym(k)  # its LLVM symbol
        self.sig: list[str] = rtsig(k)  # its result and parameter types, as RUNTIME spells them
        self.ll: list[str] = [rtll(p) for p in self.sig]  # and as LLVM types
        self.generic = False  # whether they name a type variable (RT_VARS), which a call instantiates
        for t in self.sig:
            if rt_generic(t):
                self.generic = True
        self.fx = fxmask(fx.replace("U?", "").replace("R?", ""))  # its effects (FX bits), but U? and R?
        self.q = "U?" in fx  # whether it has U? (U when the descriptor of its # parameter holds a class)
        self.rq = "R?" in fx  # and R? (R when it holds a recursive alias's edge)


def tname(t: str) -> str:
    # the CPython name of a type, for error messages
    if t == "None":
        return "NoneType"
    if t == "int+":
        return "int"
    if t == "decimal$Decimal":
        return "decimal.Decimal"
    if t == "file":
        return "TextIOWrapper"
    if is_vtuple(t):
        return "tuple"
    if is_aset(t):
        return "AbstractSet"  # (a set or a frozenset: the type does not tell)
    if t == EMPTYFS:
        return "frozenset"
    if t.startswith("opt["):
        return tname(t[4:-1]) + " | None"
    if is_union(t) or t.startswith("rec["):
        return typestr(t)
    if t == "exc":
        return "BaseException"
    if t == "dyn":
        return "Any"  # (whose type is its value's: dynamic.py)
    if t == "exctype" or is_clsval(t):
        return "type"
    if is_gen(t):
        return "generator"
    if is_coro(t):
        return "coroutine"
    if is_kw(t):
        return "dict"
    if is_fn(t):
        if t.startswith("fn[u:"):
            return "method_descriptor"
        return "builtin_function_or_method" if t.startswith("fn[b:") or t.startswith("fn[d:") else "method" if t.startswith("fn[m:") else "function"
    if is_callable(t):
        return "function"
    b = t.find("[")
    return t[:b] if b >= 0 else own_name(t)  # (a nested class's __name__, Outer.Inner's Inner: as CPython's messages)


def raising_op(op: str) -> bool:
    # does binary operator op raise on some values of builtin types (1 // 0, 0 ** -1, 1 << -1)
    return op == "/" or op == "//" or op == "%" or op == "**" or op == "<<" or op == ">>"


def raising(e: Node) -> bool:
    # is expression e an operation that may raise on values of builtin types: a division or
    # modulo, a power or shift, an index, or a call (int("x"))
    return (e.kind == "binop" and raising_op(e.s)) or e.kind == "index" or e.kind == "call"


def int_lit(e: Node) -> str:
    # the value of e if it is an int literal (or its negation), else ""
    if e.kind == "unary" and e.s == "-" and e.kids[0].kind == "int":
        return "-" + e.kids[0].s
    return e.s if e.kind == "int" else ""


def short_ascii(s: str) -> bool:
    # is s printable ASCII with at most 18 digits, so that int(s) is what CPython's is: an int of
    # 64 bits or a ValueError (not an int beyond 64 bits, or one of other digits)
    n = 0
    for c in s:
        if c < " " or c > "~":
            return False
        if c >= "0" and c <= "9":
            n += 1
    return n <= 18


def literal_format(e: Node) -> bool:
    # "...".format or "...".format_map: a method of a literal format, compiled for the format's
    # fields where it is called (Gen.str_format)
    return e.kind == "attr" and (e.s == "format" or e.s == "format_map") and e.kids[0].kind == "str"


def runtime_format(m: str) -> str:
    # the error for str.format() or str.format_map() (m), or % formatting (m "%"), of a format
    # string that only run time knows
    what = "% formatting with" if m == "%" else f"str.{m}() of"
    how = '"%d" % x' if m == "%" else f'"{{}}".{m}(...)'
    return f"{what} a format string computed at run time is not supported (only of a string literal, {how}, or of a module global that one module-level assignment binds to one, where nothing else in the program binds its name, not even as a local)"


# Unicode 15.1's (CPython 3.13's) decimal digits: the first of each run of 0-9, ASCII's too
# (runtime.py's decimal_value finds them in runtime.c's table of Unicode properties)
DECRUNS: list[int] = [0x30, 0x660, 0x6F0, 0x7C0, 0x966, 0x9E6, 0xA66, 0xAE6, 0xB66, 0xBE6, 0xC66, 0xCE6, 0xD66,
                      0xDE6, 0xE50, 0xED0, 0xF20, 0x1040, 0x1090, 0x17E0, 0x1810, 0x1946, 0x19D0, 0x1A80, 0x1A90,
                      0x1B50, 0x1BB0, 0x1C40, 0x1C50, 0xA620, 0xA8D0, 0xA900, 0xA9D0, 0xA9F0, 0xAA50, 0xABF0, 0xFF10,
                      0x104A0, 0x10D30, 0x11066, 0x110F0, 0x11136, 0x111D0, 0x112F0, 0x11450, 0x114D0, 0x11650, 0x116C0, 0x11730,
                      0x118E0, 0x11950, 0x11C50, 0x11D50, 0x11DA0, 0x11F50, 0x16A60, 0x16AC0, 0x16B50, 0x1D7CE, 0x1D7D8, 0x1D7E2,
                      0x1D7EC, 0x1D7F6, 0x1E140, 0x1E2F0, 0x1E4F0, 0x1E950, 0x1FBF0]


def fmt_index(s: str) -> int:
    # a str.format() field's argument number or item index, as CPython's get_integer reads it
    # (Unicode decimal digits, which s holds as UTF-8 bytes): -1 where s is empty or not all
    # digits (a name or key), -2 where its digits so far exceed sys.maxsize (CPython's ValueError)
    if s == "":
        return -1
    n = 0
    i = 0
    while i < len(s):
        cp = ord(s[i])
        i += 1
        if cp >= 0xC0:
            k = 1 if cp < 0xE0 else 2 if cp < 0xF0 else 3
            cp &= 0x3F >> k
            while k > 0 and i < len(s) and ord(s[i]) >= 0x80 and ord(s[i]) < 0xC0:
                cp = cp * 64 + (ord(s[i]) & 0x3F)
                i += 1
                k -= 1
        d = -1
        for z in DECRUNS:
            if cp >= z and cp < z + 10:
                d = cp - z
        if d < 0:
            return -1
        if n > (9223372036854775807 - d) // 10:
            return -2
        n = n * 10 + d
    return n


def may_raise(e: Node) -> bool:
    # does expression e hold such an operation
    if raising(e):
        return True
    for x in e.kids:
        if may_raise(x):
            return True
    return False


def plain_args(args: list[Node]) -> bool:
    # arguments passed by position, none unpacked
    for a in args:
        if a.kind == "kw" or a.kind == "starred" or a.kind == "dstar":
            return False
    return True


def is_super(e: Node) -> bool:
    # super(...)
    return e.kind == "call" and e.kids[0].kind == "name" and e.kids[0].s == "super"


def identity_default(e: Node) -> bool:
    # Numeric constants belong to the defining module, not whichever module calls it.
    return dynamic_program() and (e.kind in ["int", "float"] or (e.kind == "unary" and e.s == "-" and e.kids[0].kind in ["int", "float"]))


def is_const(e: Node) -> bool:
    # literals: re-evaluating them on every call is indistinguishable from evaluating once
    k = e.kind
    if k == "int" or k == "float" or k == "str" or k == "True" or k == "False" or k == "None" or k == "noann":
        return True
    return k == "unary" and e.s == "-" and (e.kids[0].kind == "int" or e.kids[0].kind == "float")


def is_list(t: str) -> bool:
    return t.startswith("list[")


def is_dict(t: str) -> bool:
    return t.startswith("dict[")


def is_set(t: str) -> bool:
    # set[T] or frozenset[T] (runtime.c's sets): a frozenset is a set that no method changes; and
    # aset[T], AbstractSet[T], a value that is one or the other (is_aset)
    return t.startswith("set[") or t.startswith("frozenset[") or t.startswith("aset[")


def empty_ann(t: str) -> str:
    # the annotation that types an empty list, set or dict t, as the error suggesting it shows it
    return "list[T] = []" if is_list(t) else "set[T] = set()" if is_set(t) else "dict[K, V] = {}"


def is_fset(t: str) -> bool:
    # a set that the code holding it does not change: a frozenset, or an AbstractSet's value
    return t.startswith("frozenset[") or t.startswith("aset[")


def is_aset(t: str) -> bool:
    # aset[T]: AbstractSet[T], a set[T] or a frozenset[T] as code that only reads it holds it.
    # Its elements are T's, in a table of T's kind, so len(), in, a loop, a comparison and the
    # other operand of a set's operators and methods take it as a frozenset; which of the two it
    # is, the type does not tell: repr(), isinstance() and type() of one are compile errors
    return t.startswith("aset[")


def set_base(t: str) -> str:
    # the constructor of set type t: set, frozenset, or aset
    return t[: t.find("[")]


def selem(t: str) -> str:
    # the element type of a set or frozenset
    return t[t.find("[") + 1 : -1]


def builtin_key(t: str) -> bool:
    # Immutable keys with no user equality/hash callbacks.
    return t in ["int", "float", "bool", "str", "bytes"] or (is_tuple(t) and all(builtin_key(x) for x in targs(t)))


def disjoint_keys(a: str, b: str) -> bool:
    # Prove that no key of these types can equal the other. Numeric types overlap;
    # tuple length or one disjoint component suffices only without user callbacks.
    if not builtin_key(a) or not builtin_key(b):
        return False
    if is_tuple(a) and is_tuple(b):
        xs = targs(a)
        ys = targs(b)
        return len(xs) != len(ys) or any(disjoint_keys(xs[i], ys[i]) for i in range(len(xs)))
    if is_tuple(a) or is_tuple(b):
        return True
    return a != b and not (a in ["int", "float", "bool"] and b in ["int", "float", "bool"])


def disjoint_sets(a: str, b: str) -> bool:
    return is_set(a) and is_set(b) and disjoint_keys(selem(a), selem(b))


def is_tuple(t: str) -> bool:
    return t.startswith("tuple[")


def tslots(t: str) -> int:
    # the 8-byte slots of fixed tuple type t: one per item, then, where it has promoting int items
    # (bigints.py), one more per item up to its last such: item i's Mpz word is slot len + i
    # (hislot), whatever the other items are, so tuple types that differ in which items promote
    # agree on where it is, and the first slots are the tuple of their 64-bit ints
    ts = targs(t)
    last = -1
    for i in range(len(ts)):
        if ts[i] == BIG:
            last = i
    return len(ts) + last + 1


def packed_item(t: str) -> str:
    # what the slot of a fixed tuple's item of type t holds: the item, or a promoting int's 64-bit
    # int (its Mpz word is a slot of its own past the items: hislot)
    return "int" if t == BIG else t


def hislot(t: str, i: int) -> int:
    # the slot of item i's Mpz word, for promoting int item i of fixed tuple type t (tslots)
    return len(targs(t)) + i


def is_gen(t: str) -> bool:
    # gen[Y]: a generator object that yields Y, the handle of an LLVM coroutine (a generator
    # function's call makes one): generators of every function that yields Y share the type
    return t.startswith("gen[")


def is_coro(t: str) -> bool:
    # coro[Y,S,R]: a coroutine object (a call of an async def made it), the handle of an LLVM
    # coroutine as a generator's is (coroutines.py). Y is what it yields to the code that runs it
    # and S what that sends, both None; R is what await gives once it returns. Unlike a
    # generator it is no iterator: no loop takes it
    return t.startswith("coro[")


def coro_is(t: str) -> int:
    # whether a value of static type t is a coroutine: 1 or 0 where t decides, -1 where the value
    # does (Any, an optional coroutine or a union with one), as gen_static's tests answer
    if t == "" or t == "dyn" or (is_opt(t) and is_coro(unopt(t))):
        return -1
    if is_union(t) and len([m for m in umembers(t) if is_coro(m) or m == "dyn"]) > 0:
        return -1
    return 1 if is_coro(t) else 0


def is_handle(t: str) -> bool:
    # a generator or a coroutine: an LLVM coroutine's handle, whose promise gen.promise addresses
    return t.startswith("gen[") or t.startswith("coro[")


def cret(t: str) -> str:
    # R, of a coroutine coro[Y,S,R]: what await gives
    return targs(t)[2]


def is_vtuple(t: str) -> bool:
    # Homogeneous tuples whose arity is determined during native execution.
    return t.startswith("vtuple[")


def is_opt(t: str) -> bool:
    # opt[T]: T | None for T str, int, float, bool, list, dict or tuple (a class type includes None already)
    return t.startswith("opt[")


def holds_no_object(t: str) -> bool:
    # can no value of type t be an object() (lib's object class, OBJECTC): a known type that is
    # not dynamic (Any's dyn, which holds any object) and does not include object
    return t != "" and not t.startswith("!") and t != "dyn" and "dyn[" not in t and OBJECTC not in t and "object" != unopt(t)


def unopt(t: str) -> str:
    # the type an optional value has when it is not None
    return t[4:-1] if t.startswith("opt[") else t


def is_sopt(t: str) -> bool:
    # int, float or bool | None: a pointer to an immutable box of the value (runtime.c's pys_box),
    # also of a promoting int (BIGOPT: bigints.py)
    return t == "opt[int]" or t == "opt[float]" or t == "opt[bool]" or t == BIGOPT


def pure_arg(e: Node) -> bool:
    # an argument whose value nothing evaluated before it can change, and that changes nothing: a
    # constant or an empty display (Gen.star_call leaves it for its parameter to type)
    k = e.kind
    return k in INERT or ((k == "list" or k == "dict" or k == "tuple") and len(e.kids) == 0)


def still_arg(n: Node) -> int:
    # (builtins' args_first, calls' int_args_first) 1 for an argument that runs nothing (pure_arg: a
    # constant or an empty display; a negative number; a name, whose read runs no code) or a value
    # computed already (vnode), 2 for another display or a lambda, which stay as they are, typed by
    # what takes them; else 0
    if pure_arg(n) or n.kind == "val" or n.kind == "name" or (n.kind == "unary" and n.s == "-" and n.kids[0].kind in INERT):
        return 1
    if n.kind in ["list", "tuple", "dict", "set", "listcomp", "setcomp", "dictcomp", "nestedcomp", "lambda"]:
        return 2
    return 0


def int_arg(n: Node, funcs: dict[str, FnInfo]) -> bool:
    # (builtins' args_first, calls' int_args_first) may argument n be a promoting int, which dry()
    # types wherever it stands: a name, a number, or an operator, an attribute, a subscript or a call
    # of a function of the program (funcs) on such operands. (dry() of an argument that only some
    # calls take, map() or an empty display, would report what another position does not take)
    k = n.kind
    if k == "name" or k == "int":
        return True
    if k == "unary" or k == "binop" or k == "index" or k == "attr":
        return all([int_arg(x, funcs) for x in n.kids])
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s in funcs:
        return all([int_arg(x, funcs) for x in n.kids[1:]])
    return False


def typed_alike(n: Node, funcs: dict[str, FnInfo]) -> bool:
    # (builtins' args_first) is argument n typed the same whatever type is expected of it, so that it
    # may be compiled before the method that takes it: a name, a constant, an f-string, an operator,
    # a comparison, an attribute or a subscript of such operands, or a call of a function of the
    # program with such arguments. Not a conditional expression, a boolean operator, a display, a
    # comprehension or a lambda, nor a method's or a builtin's call: the type the method expects may
    # type them (an empty display in them, list()), so they stay where the method compiles them
    k = n.kind
    if k == "name" or k == "val" or k == "fstr" or (k in INERT and k != "None" and k != "ellipsis"):
        return True
    if k == "unary" or k == "binop" or k == "cmp" or k == "index" or k == "attr":
        return all([typed_alike(x, funcs) for x in n.kids])
    if k == "call" and n.kids[0].kind == "name" and n.kids[0].s in funcs:
        return all([typed_alike(x.kids[0] if x.kind == "kw" else x, funcs) for x in n.kids[1:]])
    return False


def walrus_args(vs: list[Node]) -> bool:
    # (builtins' args_first, calls' int_args_first) does an argument bind a name with :=, which a dry
    # run of the arguments does not bind (bmethod compiles such arguments in order itself, #1381)
    return any([has_kind(v, "walrus") for v in vs])


def has_method(base: str, m: str) -> bool:
    # does builtin type base ("str", "list", "dict", "set", "file", ...) have method m that
    # Pystachy compiles (METHODS, and those Gen.bmethod and Gen.smethod dispatch themselves)
    if base == "set" or base == "frozenset":
        return m in (SETMETHODS if base == "set" else FSETMETHODS)
    return base + "." + m in METHODS or (base == "list" and m == "sort") or (base == "dict" and m == "update")


def is_kw(t: str) -> bool:
    # kw[a:A,b:B]: a function's **kwargs, the record of a call's extra keyword arguments, by name
    # and type (Gen.kw_record), which is the tuple of their values at run time
    return t.startswith("kw[")


def kw_names(t: str) -> list[str]:
    return [x[: x.find(":")] for x in targs(t)]


def kw_types(t: str) -> list[str]:
    return [x[x.find(":") + 1 :] for x in targs(t)]


def is_fn(t: str) -> bool:
    # a function as a value, typed by the function it is: fn[f:NAME] the program's function NAME (a
    # def at a module's top level), fn[b:NAME] the builtin NAME (len, math.sqrt), fn[c:N:QUAL] a def
    # or lambda inside a function (Gen.closures[N]), fn[m:C.NAME] method NAME bound to an object of
    # class C, fn[d:NAME:T] method NAME of builtin type T bound to a value ("".join), fn[u:T.NAME]
    # that method read through its type (str.lower), which takes the value first. A call through
    # it is compiled as a call of that function, of a template for the call's argument types: the
    # value holds nothing (null), but a closure's, which points to its env, and a bound method's,
    # which is the object
    return t.startswith("fn[")


def is_callable(t: str) -> bool:
    # Callable[[A, B], R]: callable[R,A,B], a pointer to an object {code, env} whose code takes the
    # env and the arguments (Gen.call_callable). A function value becomes one where a Callable is
    # expected (Gen.to_callable), so one variable, field or list may hold different functions
    return t.startswith("callable[")


def is_clsval(t: str) -> bool:
    # type[C]: the class object of ordinary class C of the program, or of a class deriving from it
    # (or NoneType's, which type(x) gives of an x that is None): a pointer to that class's
    # reflection record, a constant, which is the class's one class object (class_values.py)
    return t.startswith("type[")


def clsof(t: str) -> str:
    # the class C of class object type type[C]
    return t[5:-1]


def callable_shown(t: str) -> str:
    # callable[R,A,B] as typing writes it: Callable[[A, B], R] (its types still to be shown)
    ts = targs(t)
    return "Callable[[" + ", ".join(ts[1:]) + "], " + ts[0] + "]"


def fn_shown(t: str) -> str:
    # function value type t for a message: the function it is, as CPython's repr names it (a
    # closure's type ends with its qualified name)
    k = t[3:-1]
    if k.startswith("u:"):
        return f"<method '{k[k.find('.') + 1 :]}' of '{k[2 : k.find('.')]}' objects>"
    if k.startswith("m:"):
        return f"<bound method {short(k[2 : k.rfind('.')])}.{k[k.rfind('.') + 1 :]}>"
    if k.startswith("d:"):
        return f"<built-in method {k[2 : k.find(':', 2)]} of {tname(k[k.find(':', 2) + 1 :])} object>"
    if k.startswith("c:"):
        q = k[k.find(":", 2) + 1 :]
        return f"<function {q[: q.find('@')]} ({where(int(q[q.find('@') + 1 :]))})>"
    return f"<built-in function {k[2:]}>" if k.startswith("b:") else f"<function {short(k[2:])}>"


def meet(states: list[dict[str, str]]) -> dict[str, str]:
    # the names narrowed alike in every one of states (narrowed where paths join)
    r: dict[str, str] = {}
    for nm in states[0]:
        ok = True
        for st in states[1:]:
            ok = ok and nm in st and st[nm] == states[0][nm]
        if ok:
            r[nm] = states[0][nm]
    stale_meet(states, r)
    return r


def stale_meet(states: list[dict[str, str]], r: dict[str, str]) -> None:
    # r, the facts that hold where states join, takes a captured variable's stale type (STALE)
    # where some states have that fact and each of the others narrows the variable to that type:
    # a closure's test that a yield on one way here may have voided (unions.py's cell_void)
    for st in states:
        for k in st:
            if not k.startswith(STALE) or k in r:
                continue
            nm = k[len(STALE) :]
            ok = True
            for other in states:
                ok = ok and (other.get(k, "") == st[k] or other.get(nm, "") == st[k])
            if ok:
                r[k] = st[k]


def meet_copies(a: dict[str, str], b: dict[str, str]) -> dict[str, str]:
    # narrowed where code follows either of two compiled copies of one test, a after the one
    # and b after the other: what both hold alike (meet), and each attribute path that both
    # narrowed to one type. Each copy read a value of its own, so the fact's value is at hand
    # in no block: unions.py's path_value then reads the field again
    r: dict[str, str] = {}
    for k in a:
        if k not in b:
            continue
        if a[k] == b[k]:
            r[k] = a[k]
        elif "\t" in a[k] and "\t" in b[k] and not k.startswith("^"):
            pa = a[k].split("\t")
            pb = b[k].split("\t")
            if pa[0] == pb[0] and pa[2] == pb[2] and pa[4] == pb[4] and pa[6] == pb[6]:
                pb[5] = ""
                r[k] = "\t".join(pb)
    stale_meet([a, b], r)
    return r


def nones(e: Node) -> bool:
    # is e a list display of None items, or a dict display of constant keys and None values
    for i in range(len(e.kids)):
        x = e.kids[i]
        if (e.kind == "list" or i % 2 == 1) and x.kind != "None":
            return False
        if e.kind == "dict" and i % 2 == 0 and x.kind != "str" and x.kind != "int":
            return False
    return True


def int_fits(s: str) -> bool:
    # does int literal s (as the lexer gives it: decimal, maybe negated) fit in 64 bits
    neg = s.startswith("-")
    d = s[1:] if neg else s
    return not (len(d) > 19 or (len(d) == 19 and d > ("9223372036854775808" if neg else "9223372036854775807")))


def nonetest(n: Node) -> int:
    # n is x is None, x is not None, x == None or x != None (or None is x, None == x, ...): the
    # index of x in n.kids; -1 otherwise
    if n.kind != "cmp" or (n.s != "is" and n.s != "is not" and n.s != "==" and n.s != "!="):
        return -1
    return 0 if n.kids[1].kind == "None" else 1 if n.kids[0].kind == "None" else -1


def empty_result_type(t: str, want: str) -> str:
    # A fresh empty result has one compatible layout, or the ordinary int default.
    want = unopt(want)
    if is_union(want):
        candidates = [m for m in umembers(want) if same_kind(m, t)]
        if len(candidates) == 1:
            want = candidates[0]
    if same_kind(want, t) and "?" not in want:
        return want
    return "list[int]" if is_list(t) else "set[int]" if is_set(t) else "dict[int,int]"


def same_kind(a: str, b: str) -> bool:
    # are types a and b both lists, both dicts or both sets (a class may be named listing)
    return (is_list(a) and is_list(b)) or (is_dict(a) and is_dict(b)) or (is_set(a) and is_set(b) and is_fset(a) == is_fset(b))


def typestr(t: str) -> str:
    # type t for a message: an empty list or dict whose type is not known yet is "list" or "dict",
    # opt[T] is T | None, a builtin exception BaseException, a class its own name, a function value
    # the function (fn_shown)
    t = recnames(t.replace("[?,?]", "").replace("[?]", "").replace("int+", "int"))
    while "vtuple[" in t:
        a = t.find("vtuple[")
        b = a + 7
        depth = 1
        while depth > 0:
            depth += 1 if t[b] == "[" else -1 if t[b] == "]" else 0
            b += 1
        t = t[:a] + "tuple[" + t[a + 7:b - 1] + ", ...]" + t[b:]
    while "kw[" in t:
        # (**kwargs: the record of a call's extra keyword arguments)
        a = t.find("kw[")
        b = a + 3
        depth = 1
        while depth > 0:
            depth += 1 if t[b] == "[" else -1 if t[b] == "]" else 0
            b += 1
        k = t[a:b]
        t = t[:a] + "**kwargs(" + ", ".join([kw_names(k)[i] + "=" + typestr(kw_types(k)[i]) for i in range(len(kw_names(k)))]) + ")" + t[b:]
    while "fn[" in t:
        a = t.find("fn[")
        b = a + 3
        depth = 1
        while depth > 0:
            depth += 1 if t[b] == "[" else -1 if t[b] == "]" else 0
            b += 1
        t = t[:a] + fn_shown(t[a:b]) + t[b:]  # (a bound method's receiver type may hold brackets)
    while "callable[" in t:
        a = t.find("callable[")
        b = a + 9
        depth = 1
        while depth > 0:
            depth += 1 if t[b] == "[" else -1 if t[b] == "]" else 0
            b += 1
        t = t[:a] + callable_shown(t[a:b]) + t[b:]
    out: list[str] = []
    w = ""
    for c in t + ",":
        if c == "[" or c == "]" or c == ",":
            out.append("BaseException" if w == "exc" else "type[BaseException]" if w == "exctype" else "Any" if w == "dyn" else "Generator" if w == "gen" and c == "[" else "Coroutine" if w == "coro" and c == "[" else "AbstractSet" if w == "aset" and c == "[" else "frozenset" if w == EMPTYFS else SPECSHOW[w] if w in SPECSHOW else short(w))
            out.append(c)
            w = ""
        else:
            w += c
    return optnames(unionnames("".join(out)[:-1]))


def optnames(t: str) -> str:
    # t (a type, or a message that names types) with each opt[T] written T | None
    while "opt[" in t:
        a = t.find("opt[")
        b = a + 4
        depth = 1
        while depth > 0 and b < len(t):
            depth += 1 if t[b] == "[" else -1 if t[b] == "]" else 0
            b += 1
        x = t[a + 4 : b - 1]
        t = t[:a] + (x if x == "None" else x + " | None") + t[b:]
    return t


def identity_abi(f: FnInfo) -> bool:
    # Internal Python calls in a graph with dynamic values carry numeric provenance.
    # Foreign/runtime entry points and compiler-written dispatcher signatures keep their ABI.
    return dynamic_program() and not f.extern and not f.export and not f.pyexport and f.node.kind == "def"


def cell_boxes() -> bool:
    # Does a cell (Gen.cells) hold, beside the value of the variable it keeps, the box of a numeric
    # binding's object, which the closures that take the cell and their nonlocal writers share: in
    # a program with dynamic values, whatever the calling convention of the function that owns the
    # cell (identity_abi: an exported function's passes no boxes, but its closures read the box
    # beside the cell all the same, #2279)
    return dynamic_program()


def cell_flag_word() -> int:
    # The word of a cell that holds its variable's "is bound" flag, where a del unbinds a
    # variable that a stored generator expression reads late (FnBuild.delflags): the one after
    # the value (two words where ints promote: bigints.py) and the box (cell_boxes)
    return (2 if int_program() else 1) + (1 if cell_boxes() else 0)


def numeric_identity(t: str) -> bool:
    # Storage which may hold an int/float object's identity, including joined locals.
    u = unopt(t)
    return u in ["int", BIG, "float"] or (is_union(u) and all(m in ["int", "float", "bool", "str"] for m in umembers(u)) and any(m in ["int", "float"] for m in umembers(u)))


def closure_default_slots(c: Closure) -> int:
    # Closure defaults are values, including the two words of a promoting integer.
    return sum(2 if c.f.dtypes[j] == BIG else 1 for j in c.defs)


def folded_int(op: str, a: str, b: str) -> str:
    # A bounded integer-literal operation that CPython folds into its constant pool.
    # Never fold names/calls or an intermediate outside this compiler's int64 subset.
    # Bound shifts/powers before evaluating them in the hosted compiler; the native
    # compiler raises on overflow instead. Both leave errors for the program to run.
    x = int(a)
    y = int(b)
    if op not in ["+", "-", "*", "//", "%", "**", "<<", ">>", "&", "|", "^"]:
        return ""
    if op in ["**", "<<", ">>"] and (y < 0 or y > 63):
        return ""
    try:
        r = 0
        if op == "+":
            r = x + y
        elif op == "-":
            r = x - y
        elif op == "*":
            r = x * y
        elif op == "//":
            r = x // y
        elif op == "%":
            r = x % y
        elif op == "**":
            r = x ** y
        elif op == "<<":
            r = x << y
        elif op == ">>":
            r = x >> y
        elif op == "&":
            r = x & y
        elif op == "|":
            r = x | y
        elif op == "^":
            r = x ^ y
        return str(r) if int_fits(str(r)) else ""
    except (OverflowError, ZeroDivisionError):
        return ""


def literal(e: Node) -> bool:
    # is e a constant that CPython's compiler always makes one of: a literal, a sign on a number, or
    # a tuple of those (an operator's result may exceed its limits, "a" * 4097, and is left to run)
    k = e.kind
    if k == "int" or k == "float" or k == "str" or k == "True" or k == "False" or k == "None" or k == "ellipsis":
        return True
    if k == "unary" and (e.s == "-" or e.s == "+") and (e.kids[0].kind == "int" or e.kids[0].kind == "float"):
        return True
    if k == "tuple":
        for x in e.kids:
            if not literal(x):
                return False
        return True
    return False


def tuple_literal(e: Node) -> bool:
    # is e a tuple display that CPython's compiler always makes a constant (Gen.tuple_const): one
    # of literals (bytes too), signs on numbers and such tuples
    if e.kind != "tuple":
        return False
    for x in e.kids:
        if x.kind != "bytes" and not tuple_literal(x) and (x.kind == "tuple" or not literal(x)):
            return False
    return True


def folds(e: Node) -> bool:
    # is e a constant once CPython's AST optimizer has run (ast_opt.c): a literal, a tuple of
    # constants, or an operator applied to constants (a set display of constants is then a
    # frozenset constant, whose table decides the order of its elements)
    k = e.kind
    if k == "int" or k == "float" or k == "str" or k == "True" or k == "False" or k == "None" or k == "ellipsis":
        return True
    if k == "tuple" or k == "unary" or (k == "binop" and e.s != "%"):
        for x in e.kids:
            if not folds(x):
                return False
        return True
    return False


def empty_display(e: Node) -> bool:
    return (e.kind == "list" or e.kind == "dict") and len(e.kids) == 0


def empty_default(n: Node, name: str, kind: str) -> bool:
    # is n name.setdefault(k, []) (kind "list"), name.setdefault(k, {}) (kind "dict") or
    # name.setdefault(k, set()) (kind "set")
    if n.kind != "call" or len(n.kids) != 3 or n.kids[0].kind != "attr" or n.kids[0].s != "setdefault":
        return False
    if kind == "set":
        d = n.kids[2]
        return n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s == name and d.kind == "call" and len(d.kids) == 1 and d.kids[0].kind == "name" and d.kids[0].s == "set"
    return n.kids[0].kids[0].kind == "name" and n.kids[0].kids[0].s == name and n.kids[2].kind == kind and len(n.kids[2].kids) == 0


def key_problem(t: str) -> str:
    # why t cannot be a dict's key type, or "": ints, strs, fixed or runtime-length tuples of
    # hashable items, class objects and objects (Gen.key_problem); None and these types | None (none_key)
    if t == "int" or t == "str" or t == "bytes" or t == "exctype" or is_clsval(t) or (is_tuple(t) and key_items(t)):
        return ""  # (a class object is hashed and compared by identity)
    if is_vtuple(t) and key_items("tuple[" + targs(t)[0] + "]"):
        return ""  # (a runtime-length tuple of such items: runtime.c's hval walks its items)
    if t == "None" or (is_opt(t) and t != NONEVAR and t != NONE_ITEM and key_problem(unopt(t)) == ""):
        return ""  # (None, or a key that may be None: hash(None) is a constant, and None equals only itself)
    return f"dict keys must be int or str, objects, or tuples of int, bool, str, str | None and objects, not {typestr(t)}"


def none_key(t: str) -> bool:
    # may a dict's key (a set's element) of type t be None, as a value of the type and not as
    # the null an object's type always includes: None itself, or T | None for a key type T. Its
    # table has a descriptor's kind (runtime.c's hitem and hval hash None; eqv compares it), never
    # the int's or str's kinds 0 and 1, whose lookups take no None
    return t == "None" or (is_opt(t) and t != NONEVAR and t != NONE_ITEM)


def lookable(a: str, b: str) -> bool:
    # can a value of type a be looked up among dict keys of type b, as CPython compares them: True
    # is 1, and None (a tuple's item) is no str
    if a == b or (a == "bool" and b == "int") or (b == "str" and (a == "None" or a == "opt[str]")):
        return True
    if none_key(b) and (a == "None" or (b != "None" and lookable(unopt(a), unopt(b)))):
        return True  # (a key that may be None: None, or what its type's keys find)
    if not is_tuple(a) or not is_tuple(b) or len(targs(a)) != len(targs(b)):
        return False
    for i in range(len(targs(a))):
        if not lookable(targs(a)[i], targs(b)[i]):
            return False
    return True


def bool_for_int(a: str, b: str) -> bool:
    # does a key of type a hold a bool where the dict's keys, of type b, hold an int: the key it
    # finds is that int, but CPython's KeyError names the key as it is (KeyError: True, not 1),
    # and CPython keeps a key it adds as it is, a bool (Gen.bool_find, Gen.store_key)
    if a == "bool":
        return b == "int"
    if is_tuple(a) and is_vtuple(b):
        # (a fixed tuple among a runtime-length tuple's keys: each item against their one item type)
        for x in targs(a):
            if bool_for_int(x, targs(b)[0]):
                return True
        return False
    if not is_tuple(a) or not is_tuple(b) or len(targs(a)) != len(targs(b)):
        return False
    for i in range(len(targs(a))):
        if bool_for_int(targs(a)[i], targs(b)[i]):
            return True
    return False


def key_items(t: str) -> bool:
    for x in targs(t):
        u = unopt(x)
        if x != "int" and x != "bool" and u != "str" and u != "bytes" and x != "exctype" and not is_clsval(x) and not (is_tuple(u) and key_items(u)):
            return False
    return True


def elem(t: str) -> str:
    return t[5:-1]


def atomic_list(t: str) -> bool:
    # is t a list type whose items are never pointers (ints, floats and bools in their slots), so
    # that its item array may be memory the collector does not scan (pys_list_new_atomic; #210)
    return is_list(t) and elem(t) in ["int", "float", "bool"]


def list_identity_kind(t: str) -> int:
    # Capability only: whether the current function tracks identity is Gen's policy.
    # Bit 3 marks nullable numeric slots: null for None, otherwise a representation
    # box of the scalar. Its Python identity still belongs to the separate Dyn box.
    return 1 if t == "list[int]" else 2 if t == "list[float]" else 9 if t == "list[opt[int]]" else 10 if t == "list[opt[float]]" else 0


class ListLayout:
    # A native list's semantic item and encoded storage are different contracts.
    # int+ is a value representation; list[int] keeps eight-byte slots with an
    # optional scanned bigint companion under the program's explicit policy.
    # atomic describes ONLY the payload array, never its companions. The numeric
    # identity kind is a capability; Gen.list_id_kind decides whether to use it.
    def __init__(self, t: str, promoting: bool):
        self.element: str = elem(t)
        self.slot: str = "*" + self.element
        self.wide: bool = self.element == "int" and promoting
        self.value: str = BIG if self.wide else self.element
        self.atomic: bool = atomic_list(t)
        self.identity_kind: int = list_identity_kind(t)
        # A Python list tag is not a proof of slot layout. Box/unbox/isa share
        # the descriptor selected here with native writes' storage policy.
        self.dynamic_type: str = "pys_dyntype_list" if self.element == "dyn" else ("pys_dyntype_biglist" if self.wide else "pys_dyntype_intlist") if self.element == "int" else ""


def list_receiver_error(t: str) -> str:
    # The outer receiver must name one semantic item, not an erased ABI pointer.
    element = elem(t)
    if not is_list(t) or not t.endswith("]") or element == "":
        return "native list operation needs a concrete list receiver"
    depth = 0
    for c in element:
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
        if depth < 0 or (c == "," and depth == 0):
            return "native list operation needs a concrete list receiver"
    if depth != 0:
        return "native list operation needs a concrete list receiver"
    if element == BIG or element.startswith("%") or element.startswith("*") or element.startswith("&") or element == "#":
        return "native list operation needs a semantic item type, not a machine representation"
    return ""


def list_read_error(i: Ins, sig: list[str] | None = None) -> str:
    # Runtime reads and inline loads return the encoded slot. Decoding it (and a
    # promoting integer's companion) is a separate operation. list.len retains
    # the owner of a captured bound. Result counts remain the IR registry's job.
    runtime = i.op == "rt" and i.s in LIST_READS
    if not runtime and i.op != "list.len" and i.op != "list.load":
        return "expected a native list read"
    if runtime and sig is None:
        sig = rtsig(i.s)
    count = len(sig) - 1 if sig is not None else 1 if i.op == "list.len" else 2
    if len(i.a) != count:
        return "native list read has invalid operands"
    if i.x != "" or i.k != 0 or (len(i.b) != 0 and (not runtime or len(i.b) != 2)) or (not runtime and i.s != ""):
        return "native list read has invalid metadata"
    t = i.a[0].t
    error = list_receiver_error(t)
    if error != "":
        return error
    result = "int" if i.op == "list.len" else "dyn" if i.s == "list.get_identity" else "*" + elem(t)
    if i.t != result:
        return f"native list read result needs {result}, got {i.t}"
    for j in range(1, len(i.a)):
        if i.a[j].t != "int":
            return f"native list read operand {j} needs int, got {i.a[j].t}"
    if i.s == "list.get_identity":
        identity = list_identity_kind(t)
        if identity == 0 or i.a[-1].v != str(identity):
            return "identity list read needs the receiver's numeric identity kind"
    return ""


def list_write_error(i: Ins, promoting: bool, sig: list[str] | None = None) -> str:
    # One contract for construction and post-pass verification. Packed operands
    # retain their semantic item (*int versus *dyn), although both lower to i64.
    # A Gen's declared RtFn already owns the parsed RUNTIME signature. Borrow it
    # for repeated checks; standalone callers still read the authoritative entry.
    if i.op != "rt" or i.s not in LIST_WRITES:
        return "expected a registered native list write"
    if sig is None:
        sig = rtsig(i.s)
    if len(i.a) != len(sig) - 1 or i.t != sig[0] or len(i.r) != 0:
        return "native list write has invalid operands or results"
    if i.x != "" or i.k != 0 or (len(i.b) != 0 and len(i.b) != 2):
        return "native list write has invalid metadata"
    t = i.a[0].t
    element = elem(t)
    error = list_receiver_error(t)
    if error != "":
        return error
    variant = LIST_WRITES[i.s]
    if variant == "big" and not (element == "int" and promoting):
        return "big list write needs promoting list[int] storage"
    if variant == "identity":
        identity = list_identity_kind(t)
        if identity == 0 or i.a[-1].v != str(identity):
            return "identity list write needs the receiver's numeric identity kind"
    for j in range(len(i.a)):
        want = sig[j + 1]
        want = t if want == "S" else "*" + element if want == "*T" else want
        if i.a[j].t != want:
            return f"native list write operand {j} needs {want}, got {i.a[j].t}"
    return ""


def recursive_slot(t: str, want: str, recursive: dict[str, str]) -> bool:
    # do slot types t and want hold one type, which one names as a recursive type (*rec[JSONValue])
    # and the other spells out as that name's own type (*opt[union[bool,...,str]]): a value of
    # json.loads() stored into a dict that a display or a comprehension makes of such values
    # (ircheck.type_view's alias, for a slot)
    if not t.startswith("*") or not want.startswith("*"):
        return False
    a = t[1:]
    b = want[1:]
    if b.startswith("rec[") and b.endswith("]") and b[4:-1] in recursive and recursive[b[4:-1]] == a:
        return True
    return a.startswith("rec[") and a.endswith("]") and a[4:-1] in recursive and recursive[a[4:-1]] == b


def container_store_error(i: Ins, sig: list[str], recursive: dict[str, str]) -> str:
    # What makes an operand of rt op i (CONTAINER_STORES) no key, value or item of its receiver,
    # or "": a slot it stores (*K, *V, *T) is a slot of the receiver's, as a list write's is
    # (list_write_error), and so is a default it gives back for a value, which may be None too
    # where V's None is null ("V|None", not a box: d.get(k, None) of a dict of strs); a list whose
    # items it copies in (list[T], list.extend's U) is a list of the receiver's items, or of what
    # they are but None where None is null (a list[str] into a list[str | None]), or of None alone
    # where they may be None (a list[None] into a set[str | None]). A receiver that
    # may be None holds what its value does. A slot that claims no type (%slot) and an empty
    # container's placeholder (?) are not compared, as rt_bind binds nothing of them; a recursive
    # type's name and its own type (recursive: Gen.recursive) are one type (recursive_slot)
    if len(i.a) != len(sig) - 1 or len(i.a) < 2 or sig[1] != "S":
        return ""
    r = unopt(i.a[0].t)
    xs = targs(r) if r.endswith("]") else []
    items: dict[str, str] = {}
    if is_dict(r) and len(xs) == 2:
        items["K"] = xs[0]
        items["V"] = xs[1]
    elif (is_list(r) or is_set(r)) and len(xs) == 1:
        items["T"] = xs[0]
    stores = CONTAINER_STORES[i.s]
    for j in stores:
        v = stores[j][:1]
        if v not in items or j >= len(i.a):
            continue
        t = i.a[j].t
        form = sig[j + 1]
        if form == "U":
            if not is_list(t):
                continue  # (another iterable: list.extend converts each item it copies)
            form = "list[" + v + "]"
        bound: dict[str, str] = {}
        bound[v] = items[v]
        want = rt_subst(form, bound)
        if t == want or t == "%slot" or t == "%ptr" or "?" in t or "?" in want:
            continue
        if recursive_slot(t, want, recursive):
            continue
        if stores[j].endswith("|None") and t == "*opt[" + items[v] + "]" and not is_sopt("opt[" + items[v] + "]"):
            continue
        if is_list(want) and is_opt(items[v]) and not is_sopt(items[v]) and t == "list[" + unopt(items[v]) + "]":
            continue  # (the items as they are, where None is null: a list of None so far takes them, Gen.none_extend)
        if is_list(want) and is_opt(items[v]) and not items[v].startswith("opt[dyn") and t == "list[None]":
            # (a list of None, as set(g()) takes the items of a generator that yields None, or
            # none: each of its slots is null, which is None in every item that may be None, a
            # number's too, whose value is a box; not in a dynamic value, whose None is a box)
            continue
        return f"rt {i.s} operand {j} needs {want}, got {t}"
    return ""


def atomic_dict(t: str) -> bool:
    # is t a dict type whose values are never pointers, so that its value arrays may be memory
    # the collector does not scan (pys_dict_new_atomic; its keys' arrays have their own kind)
    return is_dict(t) and targs(t)[1] in ["int", "float", "bool"]


def gelem(t: str) -> str:
    # Y, of a generator gen[Y] (or gen[Y,S], whose send type S is not None)
    return targs(t)[0]


def gsend(t: str) -> str:
    # S, the send type of a generator gen[Y,S]: None for a gen[Y]
    a = targs(t)
    return a[1] if len(a) > 1 else "None"


def targs(t: str) -> list[str]:
    out: list[str] = []
    depth = 0
    start = t.find("[") + 1
    if start == len(t) - 1:
        return out  # tuple[]: the empty tuple
    for i in range(start, len(t) - 1):
        c = t[i]
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
        elif c == "," and depth == 0:
            out.append(t[start:i])
            start = i + 1
    out.append(t[start:-1])
    return out


def holds_dyn(t: str) -> bool:
    # is t an Any value, or a type whose values hold Any values (a container's items, a tuple's)
    return t == "dyn" or "[dyn" in t or ",dyn" in t


def typed_choice(want: str, kind: str) -> bool:
    # is want a union of typed lists (kind "list") or dicts ("dict"), and None, of which no member
    # holds Any values: a display of mixed items there is one of them, as in a module that does
    # not opt in, never a container of Any values, which no member takes
    if not is_union(unopt(want)):
        return False
    for m in umembers(unopt(want)):
        if m == "None":
            continue
        if not (is_list(m) if kind == "list" else is_dict(m)) or holds_dyn(m) or "?" in m:
            return False
    return True


def contains_typed_vtuple(t: str) -> bool:
    # Boxing converts fixed tuple/union/optional leaves recursively, but a typed
    # variadic tuple has no box conversion yet (except the canonical Any tuple).
    if is_vtuple(t):
        return t != "vtuple[dyn]"
    if is_opt(t):
        return contains_typed_vtuple(unopt(t))
    return (is_tuple(t) or is_union(t)) and any(contains_typed_vtuple(x) for x in targs(t))


def any_item(t: str) -> bool:
    # is t an Any value (dyn) or one of Any's containers, which a container holds as a box: then a
    # list or dict of it has Any's container layout too (Gen.ctype)
    return t == "dyn" or t == "list[dyn]" or t == "dict[dyn,dyn]"


def slice_items(lo: int, hi: int, st: int, n: int) -> list[int]:
    # the indices of n items that lo:hi:st selects, as CPython's slice.indices(n) gives them: -2**63
    # is an omitted bound (Gen.slice_bound), and st is not 0
    if lo == -9223372036854775808:
        lo = n - 1 if st < 0 else 0
    elif lo < 0:
        lo = max(lo + n, -1 if st < 0 else 0)
    elif lo >= n:
        lo = n - 1 if st < 0 else n
    if hi == -9223372036854775808:
        hi = -1 if st < 0 else n
    elif hi < 0:
        hi = max(hi + n, -1 if st < 0 else 0)
    elif hi >= n:
        hi = n - 1 if st < 0 else n
    return list(range(lo, hi, st))


def hpush(h: list[int], x: int) -> None:
    # h is a binary min-heap (heapq's layout)
    h.append(x)
    i = len(h) - 1
    while i > 0 and h[(i - 1) // 2] > x:
        h[i] = h[(i - 1) // 2]
        i = (i - 1) // 2
    h[i] = x


def hpop(h: list[int]) -> int:
    top = h[0]
    x = h.pop()
    if len(h) > 0:
        i = 0
        while 2 * i + 1 < len(h):
            c = 2 * i + 1
            if c + 1 < len(h) and h[c + 1] < h[c]:
                c += 1
            if x <= h[c]:
                break
            h[i] = h[c]
            i = c
        h[i] = x
    return top


def float_bits(text: str) -> int:
    # the IEEE-754 bits of float(text), via float.hex(), as a signed 64-bit int (an i64 slot's
    # value). Every NaN's are 0x7FF8000000000000, CPython's float("nan"): float.hex() shows a NaN
    # without its sign or payload
    h = float(text).hex()
    neg = h.startswith("-")
    if neg:
        h = h[1:]
    if h == "nan":
        return 9221120237041090560
    bits = 2047 << 52  # (an infinity)
    if h != "inf":
        dot = h.find(".")
        p = h.find("p")
        frac = h[dot + 1 : p] if dot >= 0 else ""
        e = 0 if h[2] == "0" else int(h[p + 1 :]) + 1023
        bits = (e << 52) | int(frac + "0" * (13 - len(frac)), 16)
    return bits - 9223372036854775807 - 1 if neg else bits


def fbits(text: str) -> str:
    # a float literal's exact IEEE-754 double as an LLVM constant that LLVM 18 to 23 all read as
    # the same bits (LLVM 23 deprecates the hexadecimal 0x form for its f0x, which older ones cannot
    # read): a finite value as repr()'s shortest decimal, which reads back as it, with the point that
    # LLVM's syntax needs (1e-09 as 1.0e-09), and an infinity or a NaN, which no decimal spells, as a
    # bitcast of its bits (float_bits). fconst() recognizes these, float_slot() gives their bits
    x = float(text)
    if x - x != 0.0:
        return f"bitcast (i64 {float_bits(text)} to double)"
    r = repr(x)
    e = r.find("e")
    return r[:e] + ".0" + r[e:] if e >= 0 and r.find(".") < 0 else r


def fconst(v: str) -> bool:
    # is v a float constant as fbits() spells it, not a value computed at run time
    return v.startswith("bitcast (i64 ") or (v != "" and (v[0].isdigit() or (v[0] == "-" and v[1:2].isdigit())))


def float_slot(v: str) -> str:
    # the bits of fbits() constant v as an i64 slot's value (a constant tuple's item, a dynamic box)
    return v[13 : v.find(" to ")] if v.startswith("bitcast (i64 ") else str(float_bits(v))


def template_ok(name: str) -> bool:
    # may a method of this name be a template, its unannotated parameters typed by each call (M2)?
    # Not __init__, whose parameters type the fields it assigns, nor a special method that CPython
    # calls implicitly, but an operator's (SPECIAL's of two parameters) and __call__, __getitem__,
    # __setitem__, __delitem__, __contains__, __enter__, __exit__ and __aexit__, which a call
    # compiles as any other (a with statement's too: its __exit__ is called with an exception, and
    # with None for each argument, as async with's __aexit__ is), and __deepcopy__, which
    # lib/copy.py calls so (the memo that copy.deepcopy() gives it is an object of its own class)
    if not (name.startswith("__") and name.endswith("__")):
        return True
    # Power may also declare an optional modulus parameter: normal call binding checks
    # its signature, rather than SPECIAL's fixed binary-method arity.
    # round(o) and round(o, n) call __round__ as written, and it returns an int for the one and an
    # object for the other: a template's parameter types each call's result.
    # A reflected operator's method is called with the left operand, as its forward method is
    # with the right one: a number on the left types its parameter.
    if name in "__radd__ __rsub__ __rmul__ __rtruediv__ __rfloordiv__ __rmod__ __rmatmul__ __rand__ __ror__ __rxor__ __rlshift__ __rrshift__ __rpow__ __rdivmod__".split():
        return True
    # divmod(o, x) calls __divmod__ as written, as round() calls __round__
    return name in "__call__ __getitem__ __setitem__ __delitem__ __contains__ __enter__ __exit__ __aexit__ __pow__ __ipow__ __deepcopy__ __round__ __divmod__".split() or (name in SPECIAL and SPECIAL[name].startswith("2:"))


def takes_self(f: FnInfo) -> bool:
    # is f a method that takes its object as its first parameter (not a static or class method)
    return f.cls != "" and f.deco == ""


def stack_keyed(f: FnInfo) -> bool:
    # whether f is a method that o[k] calls with k (__getitem__; __setitem__ for o[k] = v, and both
    # for o[k] op= v) and that a tuple k reaches as it is: a parameter that is unannotated (a
    # template's, which takes the tuple's own type) or a tuple, not a union that would box it
    return (f.name == "__getitem__" or f.name == "__setitem__") and takes_self(f) and len(f.params) >= 2 and f.vararg != 1 and f.kwarg != 1 and (f.ptypes[1] == "" or is_tuple(f.ptypes[1]))


def clone(n: Node) -> Node:
    # a copy of tree n (a class method's def, compiled again for a class that inherits it)
    c = Node(n.kind, n.s, n.line, [clone(k) for k in n.kids] if len(n.kids) > 0 or n.kind not in LEAVES else NOKIDS)
    c.pyname = n.pyname
    c.tpsource = n.tpsource
    c.chk = n.chk
    c.mchk = n.mchk
    c.outer = n.outer
    c.depth = n.depth
    c.made = n.made
    c.free = n.free
    c.src = n.src
    return c


def rename(n: Node, name: str, to: str) -> None:
    # the reads of name in n read to instead (a class method's cls is its class)
    if n.kind == "name" and n.s == name:
        put_s(n, to)
    for k in n.kids:
        rename(k, name, to)


# ---------------------------------------------------------------- the IR
# Gen builds one IFn per compiled function: blocks of instructions (Ins), each an op string
# whose fields mean what the op says (docs/typed-ir.md 3.4). Every instruction is typed.
# Once the whole program is built, lowering prints the LLVM text of each IFn (lower).
# The lists an op starts with: shared, and never changed (Gen.program checks it). An op that has
# numbers, operands or labels gets lists of its own.


def is_union(t: str) -> bool:
    # union[A,B,...]: a value of one of two or more types (A | B), none of them None, a union or an
    # optional; a pointer to a box of the value's tag (its type's, see Gen.utag) and its slot
    # (runtime.c's pys_ubox). None is null: in opt[union[...]], or where a member is a class
    return t.startswith("union[")

def umembers(t: str) -> list[str]:
    # the member types of union t, in their (sorted) order
    return targs(t)

def nullable_union_members(members: list[str], classes: dict[str, ClassInfo]) -> bool:
    # A union of references, or a union containing a native class beside scalars,
    # can hold a null box without opt[]. Complex beside scalars is a scalar member.
    references = True
    for member in members:
        if member in classes:
            if member != COMPLEXC:
                return True
        elif member != "file":
            references = False
    return references

def recnames(t: str) -> str:
    # t (a type, or a message that names types) with each rec[A], recursive alias A's named edge,
    # written A (not where rec ends a longer name: a message may quote one)
    out: list[str] = []
    i = 0
    a = t.find("rec[")
    while a >= 0:
        b = t.find("]", a)
        if b < 0:
            break
        if a > 0 and (t[a - 1].isalnum() or t[a - 1] == "_"):
            out.append(t[i : a + 4])
            i = a + 4
        else:
            out.append(t[i:a] + short(t[a + 4 : b]))
            i = b + 1
        a = t.find("rec[", i)
    out.append(t[i:])
    return "".join(out)


def unionnames(t: str) -> str:
    # t (a type, or a message that names types) with each union[A,B] written A | B
    while "union[" in t:
        a = t.find("union[")
        b = a + 6
        depth = 1
        ms: list[str] = []
        m = a + 6
        while depth > 0 and b < len(t):
            depth += 1 if t[b] == "[" else -1 if t[b] == "]" else 0
            if (depth == 1 and t[b] == ",") or depth == 0:
                ms.append(t[m:b])
                m = b + 1
            b += 1
        t = t[:a] + " | ".join(ms) + t[b:]
    return t
