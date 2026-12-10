"""A model of machine memory for running runtime.py's memory code on CPython (tools/rtcheck.py).

runtime.py reads and writes runtime.c's records and arrays through _rt's machine primitives,
which nothing checks in a compiled runtime. Here each is checked, so that fuzzing the code on
CPython finds what a compiled run would only corrupt:

- an access outside the block that an allocation gave (the allocator's byte of slack is part
  of the block; blocks are apart, so one past the end is in none);
- a read of bytes that nothing has written (pys_rt_raw zeroes nothing);
- a typed read of a slot that another type last wrote: the three alias rules of
  docs/runtime-in-subset.md, which LLVM's type-based alias analysis relies on. A record's
  fields are read and written as fields (_rt.get, _rt.set, _rt.getp, _rt.setp) and an array's
  words as words (_rt.word, _rt.put); bytes, 32-bit words and the block operations carry no
  type, and neither does what runtime.c writes;
- a sum, difference or product past 64 bits in a function that is @_rt.unchecked, whose
  arithmetic is runtime.c's: undefined there (load() rewrites those functions to check it);
- overlapping _rt.cpy ranges, and sizes below zero;
- an operation that reads more than any real one does (LIMIT): a loop that does not end.

A fault raises Fault, which is no exception of the runtime's: a test that expects CPython's
outcome reports it as a failure.

Addresses are ints; an _rt.Ptr is an interned object of its address, so that `is` compares
addresses as it does compiled. A str that the memory code made (_rt.as_str) is a Str here: a
view of its header and bytes, whose text() is the CPython str. A CPython str that the memory
code is given is copied into the heap once, with no cached count.
"""
import ast
import bisect
import operator
import os
import struct
import sys

M64 = (1 << 64) - 1
MIN = -(1 << 63)
MAX = (1 << 63) - 1


class Fault(Exception):
    """Something that a compiled runtime would not notice: a bug in runtime.py's memory code."""


class Runaway(Fault):
    """An operation that read more than any real one does: its loop has no end."""


class Ptr:
    __slots__ = ("addr",)

    def __init__(self, addr):
        self.addr = addr

    def __repr__(self):
        return f"<Ptr {self.addr:#x}>"


class Block:
    __slots__ = ("base", "size", "data", "known", "tags", "kind", "name")

    def __init__(self, base, size, kind, name):
        self.base = base
        self.size = size
        self.data = bytearray(size)
        self.known = bytearray(b"\x01" * size if kind != "raw" else size)
        self.tags = [None] * ((size + 7) // 8)
        self.kind = kind  # "scan", "atomic", "raw" (a str's) or "static"
        self.name = name


class Str(str):
    """A str in the heap: its length and bytes are read there when asked for."""
    __slots__ = ("heap", "addr")

    def __len__(self):
        return self.heap.load(self.addr, 8, "length")

    def text(self):
        n = len(self)
        return bytes(self.heap.read(self.addr + 24, n)).decode("latin-1")

    def __repr__(self):
        return f"<Str {self.addr:#x}>"

    # (a message that runtime.py makes of a str in the heap, such as a type's name, holds its text)
    def __add__(self, other):
        return self.text() + (other.text() if isinstance(other, Str) else other)

    def __radd__(self, other):
        return other + self.text()


def signed(x):
    x &= M64
    return x - (1 << 64) if x >> 63 else x


class Heap:
    LIMIT = 1000000

    def __init__(self, records):
        self.records = {name: spec.split() for name, spec in records.items()}
        self.module = None  # (runtime.py, loaded, whose functions _rt.fn names: CSide.install)
        self.reset()

    def reset(self):
        self.steps = 0  # (the reads of the operation under way: whoever starts one resets it)
        self.bases = []
        self.blocks = {}
        self.ptrs = {0: Ptr(0)}
        self.next = 0x10000
        self.strs = {}
        self.allocated = 0
        self.code = {}  # (an address that _rt.call calls -> the Python function a test put there)
        self.statics = {}  # (runtime.py's statics, _rt.static: name -> its word)
        self.fns = {}  # (and the addresses of its functions, _rt.fn: name -> the address)

    # ---- addresses
    def P(self, addr):
        addr &= M64
        p = self.ptrs.get(addr)
        if p is None:
            p = self.ptrs[addr] = Ptr(addr)
        return p

    def of(self, x):
        # the address of a reference: a Ptr, a heap Str, None, or a CPython str (copied in once)
        if isinstance(x, Ptr):
            return x.addr
        if x is None:
            return 0
        if isinstance(x, Str):
            return x.addr
        if isinstance(x, str):
            return self.str_addr(x)
        raise Fault(f"{x!r} is no reference")

    def new(self, n, kind, name=""):
        if not 0 <= n <= 1 << 40:
            raise MemoryError()
        size = n + 1  # (the allocator's byte of slack)
        base = self.next
        self.next += (size + 15 & ~15) + 32  # (apart: one past a block's end is in no block)
        b = Block(base, size, kind, name)
        self.bases.append(base)
        self.blocks[base] = b
        self.allocated += 1
        return base

    def static(self, words, name):
        # a static array of runtime.c's (a sentinel): its words are part of no allocation's slack
        base = self.next
        self.next += (len(words) * 8 + 15 & ~15) + 32
        b = Block(base, len(words) * 8, "static", name)
        for i, w in enumerate(words):
            b.data[i * 8 : i * 8 + 8] = (w & M64).to_bytes(8, "little")
        self.bases.append(base)
        self.blocks[base] = b
        return base

    def function(self, fn, name):
        # the address of a function for _rt.call: a static word of its own, as code is in no allocation
        base = self.static([0], name)
        self.code[base] = fn
        return self.P(base)

    def block(self, addr, n, what):
        if n < 0:
            raise Fault(f"{what} of {n} bytes")
        i = bisect.bisect_right(self.bases, addr) - 1
        b = self.blocks[self.bases[i]] if i >= 0 else None
        if b is None or addr + n > b.base + b.size:
            where = f"{addr - b.base} of a block of {b.size} ({b.kind} {b.name})".rstrip() if b is not None and addr < b.base + b.size + 48 else "no block"
            raise Fault(f"{what} of {n} bytes at {addr:#x}: offset {where}")
        return b

    def block_of(self, addr):
        i = bisect.bisect_right(self.bases, addr) - 1
        b = self.blocks[self.bases[i]] if i >= 0 else None
        return b if b is not None and addr < b.base + b.size else None

    # ---- typed loads and stores (tag None: no type)
    def load(self, addr, n, tag, sign=True):
        self.steps += 1
        if self.steps > self.LIMIT:
            raise Runaway(f"more than {self.LIMIT} reads in one operation: a loop that does not end")
        b = self.block(addr, n, "a read")
        o = addr - b.base
        if b.known[o : o + n] != b"\x01" * n:
            raise Fault(f"a read of {n} bytes at offset {o} of a block of {b.size} ({b.kind}) that nothing wrote")
        if tag is not None:
            if o & 7:
                raise Fault(f"a typed read at offset {o}, which no word starts at")
            have = b.tags[o >> 3]
            if have is not None and have != tag:
                raise Fault(f"a read as {tag} at offset {o} of a block of {b.size} ({b.kind}) of what was written as {have}")
        return int.from_bytes(b.data[o : o + n], "little", signed=sign)

    def store(self, addr, n, value, tag):
        if not isinstance(value, int):
            raise Fault(f"a store of {value!r}, which is no int")
        if tag is not None and not MIN <= value <= MAX:
            raise Fault(f"a store of {value}, which does not fit in 64 bits")
        b = self.block(addr, n, "a write")
        o = addr - b.base
        data = (value & ((1 << 8 * n) - 1)).to_bytes(n, "little")
        if b.kind == "static" and b.name.startswith("empty") and b.data[o : o + n] != data:
            raise Fault(f"a write that changes the sentinel {b.name}")  # (runtime.c stores its kind's own bits again)
        if tag is not None and o & 7:
            raise Fault(f"a typed write at offset {o}, which no word starts at")
        b.data[o : o + n] = data
        b.known[o : o + n] = b"\x01" * n
        for s in range(o >> 3, (o + n + 7) >> 3):
            if s < len(b.tags):
                b.tags[s] = tag

    def read(self, addr, n):
        # n bytes as runtime.c or the test reads them: no type, but they are written ones
        if n == 0:
            return b""
        b = self.block(addr, n, "a read")
        o = addr - b.base
        if b.known[o : o + n] != b"\x01" * n:
            raise Fault(f"a read of {n} bytes at offset {o} of a block of {b.size} ({b.kind}), some of which nothing wrote")
        return bytes(b.data[o : o + n])

    def write(self, addr, data):
        if len(data) == 0:
            return
        b = self.block(addr, len(data), "a write")
        o = addr - b.base
        b.data[o : o + len(data)] = data
        b.known[o : o + len(data)] = b"\x01" * len(data)
        for s in range(o >> 3, (o + len(data) + 7) >> 3):
            if s < len(b.tags):
                b.tags[s] = None

    def words(self, addr, n):
        raw = self.read(addr, n * 8)
        return [int.from_bytes(raw[i * 8 : i * 8 + 8], "little", signed=True) for i in range(n)]

    def copy(self, dst, src, n, overlap):
        if n < 0:
            raise Fault(f"a copy of {n} bytes")
        if n == 0:
            return  # (any addresses: a copy of nothing reads and writes nothing)
        if not overlap and dst != src and dst < src + n and src < dst + n:
            raise Fault(f"_rt.cpy of {n} bytes between overlapping ranges ({dst:#x}, {src:#x}): _rt.move copies those")
        s = self.block(src, n, "a read")
        d = self.block(dst, n, "a write")
        so = src - s.base
        do = dst - d.base
        data = bytes(s.data[so : so + n])
        if d.kind == "static" and d.name.startswith("empty") and d.data[do : do + n] != data:
            raise Fault(f"a write that changes the sentinel {d.name}")
        known = bytes(s.known[so : so + n])
        d.data[do : do + n] = data
        d.known[do : do + n] = known  # (bytes that nothing wrote may be copied: reading them is the fault)
        for t in range(do >> 3, (do + n + 7) >> 3):
            if t < len(d.tags):
                d.tags[t] = None

    # ---- strs
    def str_addr(self, s):
        key = id(s)
        have = self.strs.get(key)
        if have is None:
            have = self.strs[key] = (s, self.new_str(s.encode("latin-1"), 0))
        return have[1]

    def new_str(self, data, chars1):
        # a Str of runtime.c's: length, cached dict hash, cached count of code points + 1 (0: unset)
        a = self.new(24 + len(data), "atomic", "str")
        self.write(a, len(data).to_bytes(8, "little") + bytes(8) + chars1.to_bytes(8, "little") + data + b"\0")
        self.blocks[a].tags[0] = "length"
        return a

    def as_str(self, addr):
        if addr == 0:
            return None
        s = Str("")
        s.heap = self
        s.addr = addr
        return s

    def field(self, spec):
        rec, _, name = spec.partition(".")
        fields = self.records.get(rec)
        if fields is None:
            raise Fault(f"'{spec}' names no record of the runtime (RTRECORDS)")
        for i, f in enumerate(fields):
            if f.rstrip("*") == name:
                return i * 8, f.endswith("*")
        raise Fault(f"'{spec}' is no field of a record of the runtime (RTRECORDS)")


def primitives(heap):
    """_rt's machine primitives on heap, by name."""
    def nil():
        return heap.P(0)

    def ptr(i):
        return heap.P(i)

    def addr(p):
        return signed(heap.of(p))

    def ref(x):
        return heap.P(heap.of(x))

    def as_str(x):
        return x if isinstance(x, str) else heap.as_str(heap.of(x))

    def word(p, i):
        return heap.load(heap.of(p) + 8 * i, 8, "rt.word")

    def put(p, i, v):
        heap.store(heap.of(p) + 8 * i, 8, v, "rt.word")

    def byte_at(p, i):
        return heap.load(heap.of(p) + i, 1, None, False)

    def put_byte(p, i, v):
        heap.store(heap.of(p) + i, 1, v, None)

    def i32_at(p, i):
        return heap.load(heap.of(p) + 4 * i, 4, None)

    def put_i32(p, i, v):
        heap.store(heap.of(p) + 4 * i, 4, v, None)

    def at(p, i):
        return heap.P(heap.of(p) + 8 * i)

    def offset(p, n):
        return heap.P(heap.of(p) + n)

    def tag(spec, pointer):
        return "length" if spec == "Str.len" else "rt.ptr" if pointer else "rt.int"

    def get(p, spec):
        o, pointer = heap.field(spec)
        if pointer:
            raise Fault(f"_rt.get of {spec}, which holds an address")
        return heap.load(heap.of(p) + o, 8, tag(spec, pointer))

    def set_(p, spec, v):
        o, pointer = heap.field(spec)
        if pointer:
            raise Fault(f"_rt.set of {spec}, which holds an address")
        heap.store(heap.of(p) + o, 8, v, tag(spec, pointer))

    def getp(p, spec):
        o, pointer = heap.field(spec)
        if not pointer:
            raise Fault(f"_rt.getp of {spec}, which holds a word")
        return heap.P(heap.load(heap.of(p) + o, 8, tag(spec, pointer), False))

    def setp(p, spec, q):
        o, pointer = heap.field(spec)
        if not pointer:
            raise Fault(f"_rt.setp of {spec}, which holds a word")
        heap.store(heap.of(p) + o, 8, signed(heap.of(q)), tag(spec, pointer))

    def field(p, spec):
        return heap.P(heap.of(p) + heap.field(spec)[0])

    def sizeof(rec):
        if rec not in heap.records:
            raise Fault(f"'{rec}' is no record of the runtime (RTRECORDS)")
        return 8 * len(heap.records[rec])

    def local(rec):
        # a record in the caller's frame: a block of its own here, which nothing frees (a frame's
        # lifetime is the function's, which the code that takes its address keeps to)
        if rec not in heap.records:
            raise Fault(f"'{rec}' is no record of the runtime (RTRECORDS)")
        return heap.P(heap.new(8 * len(heap.records[rec]), "frame", rec))

    def words(n):
        if not 1 <= n <= 256:
            raise Fault(f"_rt.words({n}): from 1 to 256 words")
        return heap.P(heap.new(8 * n, "frame", "words"))

    def move(d, s, n):
        heap.copy(heap.of(d), heap.of(s), n, True)

    def cpy(d, s, n):
        heap.copy(heap.of(d), heap.of(s), n, False)

    def fill(p, b, n):
        if n < 0:
            raise Fault(f"a fill of {n} bytes")
        heap.write(heap.of(p), bytes([b & 255]) * n)

    def cmp(a, b, n):
        if n < 0:
            raise Fault(f"a comparison of {n} bytes")
        x = heap.read(heap.of(a), n)
        y = heap.read(heap.of(b), n)
        # (memcmp's sign is what C promises: its size is not the bytes' difference everywhere)
        return (x > y) * 77 - (x < y) * 77

    def null(x):
        return x is None or (isinstance(x, Ptr) and x.addr == 0)

    def static(name):
        # a word of runtime.py's own, zero at first, which each function naming it shares
        if name not in heap.statics:
            heap.statics[name] = heap.P(heap.static([0], "static " + name))
        return heap.statics[name]

    def fn(name):
        # the address of runtime.py's function name, which C code calls (an unwind action)
        if not name.startswith("pys_") or heap.module is None or not callable(getattr(heap.module, name, None)):
            raise Fault(f"_rt.fn of {name!r}, which runtime.py does not define")
        if name not in heap.fns:
            heap.fns[name] = heap.function(getattr(heap.module, name), name)
        return heap.fns[name]

    def call(f, *args):
        # the code at f, which runtime.py calls with ints as C calls an I (*)(I, ...)
        fn = heap.code.get(heap.of(f))
        if fn is None:
            raise Fault(f"_rt.call of {heap.of(f):#x}, which holds no function")
        if len(args) > 8 or not all(type(a) is int for a in args):
            raise Fault(f"_rt.call with {args!r}: up to eight ints")
        return signed(fn(*args))

    out = dict(nil=nil, ptr=ptr, addr=addr, ref=ref, as_str=as_str, word=word, put=put, byte_at=byte_at, put_byte=put_byte,
               i32_at=i32_at, put_i32=put_i32, at=at, offset=offset, get=get, getp=getp, setp=setp, field=field, sizeof=sizeof,
               move=move, cpy=cpy, fill=fill, cmp=cmp, null=null, local=local, words=words, call=call, static=static, fn=fn)
    out["set"] = set_
    return out


def nsw(op, a, b):
    # + - * and unary - (neg, of b) of a function that is @_rt.unchecked: runtime.c's signed
    # arithmetic, undefined past 64 bits (floats are not its business: -x of a float is its fneg,
    # which -0.0 is of 0.0)
    r = a + b if op == "+" else a - b if op == "-" else -b if op == "neg" else a * b
    if type(r) is int and not MIN <= r <= MAX:
        raise Fault(f"{'' if op == 'neg' else a} {'-' if op == 'neg' else op} {b} overflows 64 bits in an @_rt.unchecked function")
    return r


def shift(op, a, n):
    # << and >> there: by the count's low six bits, >> keeping the sign
    n &= 63
    return signed(a << n) if op == "<<" else signed(a) >> n


class Unchecked(ast.NodeTransformer):
    """Rewrite the arithmetic of @_rt.unchecked functions to what it is compiled: nsw and shift."""
    OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}
    SHIFTS = {ast.LShift: "<<", ast.RShift: ">>"}

    def __init__(self):
        self.on = False

    def visit_FunctionDef(self, node):
        was = self.on
        self.on = any(isinstance(d, ast.Attribute) and d.attr == "unchecked" for d in node.decorator_list)
        self.generic_visit(node)
        self.on = was
        return node

    def call(self, name, op, a, b, at):
        f = ast.Attribute(ast.Name("_rt", ast.Load()), name, ast.Load())
        return ast.copy_location(ast.Call(f, [ast.Constant(op), a, b], []), at)

    def visit_BinOp(self, node):
        self.generic_visit(node)
        if self.on and type(node.op) in self.OPS:
            return self.call("nsw", self.OPS[type(node.op)], node.left, node.right, node)
        if self.on and type(node.op) in self.SHIFTS:
            return self.call("shift", self.SHIFTS[type(node.op)], node.left, node.right, node)
        return node

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        if self.on and isinstance(node.op, ast.USub) and not isinstance(node.operand, ast.Constant):
            return self.call("nsw", "neg", ast.Constant(0), node.operand, node)
        return node

    def visit_AugAssign(self, node):
        self.generic_visit(node)
        if self.on and isinstance(node.target, ast.Name) and (type(node.op) in self.OPS or type(node.op) in self.SHIFTS):
            read = ast.copy_location(ast.Name(node.target.id, ast.Load()), node)
            if type(node.op) in self.OPS:
                value = self.call("nsw", self.OPS[type(node.op)], read, node.value, node)
            else:
                value = self.call("shift", self.SHIFTS[type(node.op)], read, node.value, node)
            return ast.copy_location(ast.Assign([node.target], value), node)
        return node


def load(path, name="runtime"):
    """runtime.py as a CPython module whose @_rt.unchecked functions check their arithmetic."""
    import types
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    tree = ast.fix_missing_locations(Unchecked().visit(tree))
    mod = types.ModuleType(name)
    mod.__file__ = os.path.abspath(path)
    sys.modules[name] = mod
    exec(compile(tree, path, "exec"), mod.__dict__)
    return mod


class CSide:
    """What runtime.py's memory code calls in runtime.c, on a Heap: the allocators, the lists'
    sentinels, the kind of an item array, the opt-in test and the identity companions' boxes.
    It reads and writes as C does, with no type that runtime.py's analysis knows."""
    LEN, CAP, A, IDS = 0, 8, 16, 24

    def __init__(self, heap, opt_in=0):
        self.heap = heap
        self.opt = opt_in
        self.setup()

    def setup(self):
        h = self.heap
        self.empty_list = h.static([0], "empty_list")
        self.empty_atomic = h.static([0], "empty_atomic")
        self.empty_inline = h.static([0], "empty_inline")
        self.empty_ids = {k: h.static([k], "empty_identity") for k in (1, 2, 3, 9, 10)}
        self.utf8_rows = None
        self.boxes = {}
        self.on_eq = None
        self.objs = {}   # an object's address: the CPython object that is its element or key
        self.dicts = {}  # a Dict's address: the keys it holds, as CPython values
        self.probes = 0  # the idx slots that the dicts' probes have visited (runtime.c's DICT_PROBE)
        self.busy = set()  # the containers whose repr is under way (pys_repr_enter)
        self.eqs = 0     # the comparisons the walks made (runtime.c's EQ_PROBE)
        self.keyeqs = 0  # the keys that the dict probes compared by the walks (DICT_KEYEQ)
        self.generic_hashes = 0  # and the keys hashed by their class (DICT_HASH_GENERIC)
        self.dtypes = {}  # the DynTypes of the boxes that rtcheck makes, made at their first use
        self.eh = 1      # the program has try or with (pys_rt_eh)
        self.unwind = []  # the unwind actions registered: (the code's address, its argument)
        self.pushed = 0  # (and how many were ever)

    # ---- raw words
    def w(self, addr):
        return int.from_bytes(self.heap.read(addr, 8), "little", signed=True)

    def put(self, addr, v):
        self.heap.write(addr, (v & M64).to_bytes(8, "little"))

    # ---- what runtime.py declares
    def pys_alloc(self, n):
        return self.heap.P(self.heap.new(n, "scan"))

    def pys_alloc_atomic(self, n):
        return self.heap.P(self.heap.new(n, "atomic"))

    def pys_rt_raw(self, n):
        return self.heap.P(self.heap.new(n, "raw"))

    def pys_rt_oom(self):
        raise MemoryError()

    def pys_rt_opt_in(self):
        return self.opt

    def pys_rt_empty_list(self):
        return self.heap.P(self.empty_list)

    def pys_rt_empty_atomic(self):
        return self.heap.P(self.empty_atomic)

    def pys_rt_empty_inline(self):
        return self.heap.P(self.empty_inline)

    def empty_identity(self, kind):
        if kind & 8:
            return self.empty_ids[9 if kind & 3 == 1 else 10]
        return self.empty_ids[1 if kind & 3 == 1 else 2 if kind & 3 == 2 else 3]

    def pys_rt_empty_identity(self, kind):
        return self.heap.P(self.empty_identity(kind))

    def pys_rt_utf8_rows(self):
        # runtime.c's table of runtime.py's pys_rt_utf8_row, made at its first use
        if self.utf8_rows is None:
            self.utf8_rows = self.heap.static([self.rt.pys_rt_utf8_row(b) for b in range(256)], "utf8_rows")
        return self.heap.P(self.utf8_rows)

    def pys_rt_atomic_items(self, a):
        addr = self.heap.of(a)
        if addr == self.empty_atomic:
            return 1
        b = self.heap.block_of(addr)
        return int(b is not None and b.kind == "atomic")

    def box(self, value):
        a = self.heap.new(16, "atomic", "box")
        self.boxes[a] = value
        return a

    def list_box(self, value, kind):
        if not self.opt:
            raise Fault("list_box in a program that does not opt in")
        if kind & 8:
            raise Fault("the model has no optional numeric slots")
        return 0 if kind & 3 == 3 else self.box(value)

    def pys_rt_list_box(self, value, kind):
        return self.list_box(value, kind)

    def big_list(self, l):
        ids = self.w(l + self.IDS)
        return int(ids != 0 and self.w(ids) & 3 == 3)

    def pys_rt_big_list(self, l):
        return self.big_list(self.heap.of(l))

    def list_identity(self, l, kind):
        # runtime.c's pys_list_identity and list_identity_slow
        ids = self.w(l + self.IDS)
        if ids != 0 and not self.w(ids) & 4 and not (kind & 3 == 1 and self.big_list(l)):
            return
        if not self.opt:
            raise Fault("list_identity_slow in a program that does not opt in")
        n = self.w(l + self.LEN)
        cap = self.w(l + self.CAP)
        if self.big_list(l) and kind & 3 == 1:
            if cap == 0:
                self.put(l + self.IDS, self.empty_ids[1])
                return
            a = self.w(l + self.A)
            for i in range(n):
                m = self.w(ids + 8 * (i + 1)) if self.w(a + 8 * i) == MIN else 0
                self.put(ids + 8 * (i + 1), self.box(("big", m) if m else self.w(a + 8 * i)))
            self.put(ids, 1)
            return
        if ids == 0:
            ids = self.heap.new((cap + 1) * 8, "scan", "ids")
            self.put(ids, kind & 11)
            self.put(l + self.IDS, ids)
        a = self.w(l + self.A)
        for i in range(n):
            if self.w(ids + 8 * (i + 1)) == 0:
                self.put(ids + 8 * (i + 1), self.list_box(self.w(a + 8 * i), self.w(ids)))
        self.put(ids, self.w(ids) & 11)

    def pys_list_identity(self, l, kind):
        self.list_identity(self.heap.of(l), kind)

    # ---- what the searches and the promoting ints' companions call
    def text(self, addr):
        return self.heap.read(addr + 24, self.w(addr)).decode("latin-1")

    def pys_rt_not_in_list(self, x, d):
        d = self.text(self.heap.of(d))
        raise ValueError(("None" if d == "s" and x == 0 else repr(self.text(x)) if d == "s" else str(x)) + " is not in list")

    def pys_dyn_big(self, lo, hi):
        # runtime.c's box of a promoting int (an Any value's too): a small int's, or a wide one's
        # of its Mpz, which the list tests also find by address (boxes)
        hi = self.heap.of(hi)
        a = self.heap.new(16, "scan" if hi else "atomic", "dyn")
        self.put(a, self.dyntype("bigint" if hi else "int"))
        self.put(a + 8, hi if hi else lo)
        self.boxes[a] = ("big", hi) if hi else lo
        return self.heap.P(a)

    def pys_dyn_big_ptr(self, x):
        v = self.boxes[self.heap.of(x)]
        return self.heap.P(v[1] if isinstance(v, tuple) else 0)

    # ---- what the sets call: the hash and the equality of the elements that a type descriptor
    # describes (here CPython objects, whose __hash__ and __eq__ are the program's), the memory
    # of a key table, Mpz, and the dict whose keys a set takes
    SET_MASK, SET_KEYS = 24, 40

    def new_mpz(self, value):
        # an Mpz of value as mpz.c lays it out: its size (the count of its 30-bit digits, negative
        # for a negative value) and the digits, the least significant first, in 32-bit slots
        u, digits = abs(value), []
        while u:
            digits.append(u & 0x3FFFFFFF)
            u >>= 30
        a = self.heap.new(8 + 4 * len(digits), "atomic", "mpz")
        self.put(a, -len(digits) if value < 0 else len(digits))
        for i, d in enumerate(digits):
            self.heap.write(a + 8 + 4 * i, d.to_bytes(4, "little"))
        return a

    def mpz_result(self, v):
        return self.heap.P(self.new_mpz(v))

    def pys_mpz_binop(self, a, b, op):
        x, y = self.mpz_value(self.heap.of(a)), self.mpz_value(self.heap.of(b))
        if op in (3, 4) and y == 0:
            raise ZeroDivisionError("integer modulo by zero" if op == 4 else "integer division or modulo by zero")
        if not 0 <= op <= 7:
            raise ValueError("invalid mpz operation")
        return self.mpz_result((x + y, x - y, x * y, 0, 0, x & y, x | y, x ^ y)[op] if op not in (3, 4) else x // y if op == 3 else x % y)

    def pys_mpz_unary(self, a, op):
        x = self.mpz_value(self.heap.of(a))
        if not 0 <= op <= 2:
            raise ValueError("invalid mpz operation")
        return self.mpz_result((-x, abs(x), ~x)[op])

    def pys_mpz_shift(self, a, count, right):
        x = self.mpz_value(self.heap.of(a))
        if count < 0:
            raise ValueError("negative shift count")
        if count == 0 or x == 0:
            return a  # (mpz.c's: the operand itself)
        if not right and count > (1 << 24):
            raise Fault("a shift the model will not make")
        return self.mpz_result(x >> count if right else x << count)

    def pys_mpz_pow(self, a, e):
        if e < 0:
            raise ValueError("mpz exponent must be nonnegative")
        x = self.mpz_value(self.heap.of(a))
        if abs(x) > 1 and e > (1 << 16):
            raise Fault("a power the model will not make")
        return self.mpz_result(x ** e)

    def pys_mpz_bit_length(self, a):
        return self.mpz_value(self.heap.of(a)).bit_length()

    def pys_mpz_from_int(self, v):
        return self.mpz_result(v)

    def pys_mpz_from_str(self, s, base):
        return self.mpz_result(int(s.text(), base))

    def pys_mpz_str(self, a):
        return self.heap_str(str(self.mpz_value(self.heap.of(a))))

    def mpz_value(self, a):
        # the int that the Mpz at address a is, whoever made it
        size = self.w(a)
        v = 0
        for i in reversed(range(abs(size))):
            v = v << 30 | int.from_bytes(self.heap.read(a + 8 + 4 * i, 4), "little")
        return -v if size < 0 else v

    def new_obj(self, obj):
        a = self.heap.new(16, "scan", "object")
        self.objs[a] = obj
        return a

    def element(self, k, kind):
        # the CPython value of word k of a set or a dict of this kind
        return k if kind & ~2 == 0 else self.text(k) if kind & ~2 == 1 else self.objs[k] if self.text(kind & ~2).lstrip("!")[0] not in "ib" else k

    def pys_mpz_hash(self, m):
        return hash(self.mpz_value(self.heap.of(m)))

    def pys_mpz_cmp(self, a, b):
        x, y = self.mpz_value(self.heap.of(a)), self.mpz_value(self.heap.of(b))
        return (x > y) - (x < y)

    def pys_rt_set_keyerr(self, s, k):
        raise KeyError(self.element(k, self.w(self.heap.of(s) + 8)))

    def pys_rt_dyn_set_key(self, s, k):
        # runtime.c's: in a set of Any values (descriptor A), a set is looked up as the frozenset of
        # its elements; any other key, and a key of any other set, as it is
        d = self.w(self.heap.of(s) + 8)
        if d <= 1 or self.text(d) != "A" or self.w(self.w(k)) != 13:
            return k
        return self.heap.of(self.new_box("frozenset", self.heap.of(self.rt.pys_set_copy(self.heap.P(self.w(k + 8))))))

    # ---- Any values: runtime.c's DynTypes (kind, desc, name, cls, base, flags, ops, refl, type) and
    # boxes (t, v), of the types that rtcheck's dynamic tests make
    DTYPES = {"none": (0, "?s", "NoneType"), "bool": (1, "b", "bool"), "int": (2, "i", "int"), "bigint": (2, "j", "int"),
              "float": (3, "f", "float"), "str": (4, "s", "str"), "list": (5, "LA", "list"), "dict": (6, "DAA", "dict"),
              "tuple": (7, "VA", "tuple"), "set": (13, "SA", "set"), "frozenset": (14, "FA", "frozenset"),
              "iter0": (10, "Q", "list_iterator"), "iter1": (10, "Q", "tuple_iterator"), "iter2": (10, "Q", "dict_keyiterator"),
              "iter3": (10, "Q", "str_ascii_iterator"), "iter4": (10, "Q", "set_iterator"), "iter5": (10, "Q", "list_reverseiterator"),
              "iter6": (10, "Q", "dict_reversekeyiterator"), "iter7": (10, "Q", "reversed"), "iter8": (10, "Q", "range_iterator")}

    def dyntype(self, name):
        if name not in self.dtypes:
            kind, desc, shown = self.DTYPES[name]
            h = self.heap
            self.dtypes[name] = h.static([kind, h.new_str(desc.encode(), 0), h.new_str(shown.encode(), 0), -1, 0, 0, 0, 0, 0],
                                         "dyntype " + name)
        return self.dtypes[name]

    def new_box(self, name, v):
        a = self.heap.new(16, "scan", "dyn")
        self.put(a, self.dyntype(name))
        self.put(a + 8, v)
        return self.heap.P(a)

    def pys_rt_bkeyerr(self, m):
        raise KeyError(self.mpz_value(self.heap.of(m)))

    def pys_rt_raise_args(self, kind, msg, args):
        # runtime.c's raise of kind(...) whose str() is msg and whose repr() shows args: CPython's
        # exception of those args, which must make msg, holding their text for rtcheck's repr. A
        # codec's error keeps the arguments it was made with when its decoder raises it for a
        # later error, whose position and reason (in msg) it then holds
        def text(s):
            return (s.text() if isinstance(s, Str) else s).encode("latin-1").decode("utf-8", "surrogatepass")
        import builtins
        import re
        e = getattr(builtins, text(kind))(*ast.literal_eval("(" + text(args) + ",)"))
        at = re.search(r" in position (\d+)(?:-(\d+))?: (.*)\Z", text(msg), re.S) if isinstance(e, UnicodeError) else None
        if at:
            e.start, e.end, e.reason = int(at[1]), int(at[2] or at[1]) + 1, at[3]
        if str(e) != text(msg):
            raise Fault(f"{text(kind)}({text(args)}) makes the message {str(e)!r}, not {text(msg)!r}")
        e.pys_args = text(args)
        raise e

    def pys_rt_dict_lacks(self, d, k, h, m, c):
        d = self.heap.of(d)
        m = self.heap.of(m)
        return int((self.mpz_value(m) if m else self.element(k, self.w(d + 8))) not in self.dicts[d])

    # ---- what the dicts call: the hash and the probes of the keys that a type descriptor
    # describes, the KeyError, the box of a value and the count of the slots that probes visit
    D_KIND, D_SIZE, D_KEYS, D_HS, D_IDX = 8, 24, 32, 48, 56

    def i32(self, addr):
        return int.from_bytes(self.heap.read(addr, 4), "little", signed=True)

    def pys_rt_probe(self):
        self.probes += 1

    def pys_rt_hash_str(self, s):
        return self.rt.pys_hash_str(self.heap.as_str(self.heap.of(s)))

    def pys_big_box(self, v, m):
        m = self.heap.of(m)
        return self.heap.P(self.box(("big", m) if m else v))

    def pys_rt_dict_keyerr(self, d, k):
        raise KeyError(self.element(k, self.w(self.heap.of(d) + self.D_KIND)))

    def heap_str(self, s):
        return self.heap.as_str(self.heap.new_str(s.encode("utf-8"), 0))

    def pys_repr_enter(self, p):
        a = self.heap.of(p)
        if a in self.busy:
            return 0
        self.busy.add(a)
        return 1

    def pys_repr_leave(self, p):
        self.busy.discard(self.heap.of(p))

    def pys_obj_eq(self, c, a, b):
        if c < 0:
            return hash(self.objs[a])
        if self.on_eq is not None:
            self.on_eq()
        return int(self.objs[a] == self.objs[b])

    def pys_obj_cmp(self, c, op, a, b):
        x, y = self.objs[a], self.objs[b]
        return int(x < y if op == 0 else x <= y if op == 1 else x > y if op == 2 else x >= y)

    def pys_obj_repr(self, c, a, b):
        return self.heap_str(repr(self.objs[a]))

    def pys_str(self, p, n):
        return self.heap.as_str(self.heap.new_str(self.heap.read(self.heap.of(p), n), n + 1 if n < 2 else 0))

    def pys_str_float(self, x):
        return self.heap_str(repr(x))

    def pys_rt_byte1(self, c):
        return self.heap.as_str(self.heap.new_str(bytes([c]), 2))

    def pys_rt_str0(self):
        return self.heap.as_str(self.heap.new_str(b"", 1))

    def pys_rt_ord_error(self, n):
        raise TypeError(f"ord() expected a character, but string of length {n} found")

    def pys_rt_printable(self, c):
        return int(chr(c).isprintable())

    def pys_rt_mpz_digits(self, m):
        try:
            return self.heap.P(self.heap.new_str(str(self.mpz_value(self.heap.of(m))).encode(), 0))
        except ValueError:  # (CPython's limit of 4300 digits, runtime.c's too)
            return self.heap.P(0)

    def pys_rt_mpz_cmp_float(self, m, x):
        v = self.mpz_value(self.heap.of(m))
        return 2 if x != x else (v > x) - (v < x)

    def pys_rt_rec_deep(self, cmp):
        raise RecursionError("maximum recursion depth exceeded in comparison" if cmp else "maximum recursion depth exceeded while getting the repr of an object")

    def pys_rt_digits_deep(self):
        raise ValueError("Exceeds the limit (4300 digits) for integer string conversion; use sys.set_int_max_str_digits() to increase the limit")

    TYPE_NAMES = {"i": "int", "J": "int", "b": "bool", "f": "float", "s": "str", "L": "list", "D": "dict", "T": "tuple", "V": "tuple",
                  "S": "set", "F": "frozenset", "C": "type", "Y": "type", "n": "NoneType"}

    def pys_rt_order_error(self, op, ca, cb, ea, eb):
        if self.heap.of(ea):
            raise Fault("the model has no exceptions")
        o = ("<", "<=", ">", ">=")[op]
        raise TypeError(f"'{o}' not supported between instances of '{self.TYPE_NAMES.get(chr(ca), 'object')}' and '{self.TYPE_NAMES.get(chr(cb), 'object')}'")

    def pys_rt_eq_probe(self):
        self.eqs += 1

    # ---- and what runtime.py's hashes and probes of keys by descriptor ask of runtime.c: the counts
    # that tools/dictprobe.c takes, and for a dynamic value, which the model has none of, the
    # addresses of builtin DynTypes and None's box, a box's type test, a native list's identity
    # companion and the iterators
    def pys_rt_keyeq_probe(self):
        self.keyeqs += 1

    def pys_rt_hash_generic_probe(self):
        self.generic_hashes += 1

    def pys_dyn_role_isa(self, x, t):
        raise Fault("the model has no dynamic values")

    def pys_rt_dyntype_bigint(self):
        return self.heap.P(self.dyntype("bigint"))

    def pys_rt_dyntype_int(self):
        return self.heap.P(self.dyntype("int"))

    def pys_rt_dyntype_bool(self):
        return self.heap.P(self.dyntype("bool"))

    def pys_dyn_int(self, v):
        if not MIN <= v <= MAX:
            # (the model's ints are CPython's: an int past 64 bits that runtime.py's checked
            # arithmetic made would have raised this where it was made)
            raise OverflowError("integer result does not fit in 64 bits")
        return self.new_box("int", v)

    def pys_dyn_ref(self, t, p):
        a = self.heap.new(16, "scan", "dyn")
        self.put(a, self.heap.of(t))
        self.put(a + 8, self.heap.of(p))
        return self.heap.P(a)

    def pys_rt_dyntype_str(self):
        return self.heap.P(self.dyntype("str"))

    def pys_rt_dyntype_list(self):
        return self.heap.P(self.dyntype("list"))

    def pys_rt_dyntype_tuple(self):
        return self.heap.P(self.dyntype("tuple"))

    def pys_rt_dyntype_dict(self):
        return self.heap.P(self.dyntype("dict"))

    def pys_rt_dyntype_intlist(self):
        raise Fault("the model has no dynamic values")

    def pys_rt_dyn_none(self):
        raise Fault("the model has no dynamic values")

    def pys_rt_dyn_native(self, o):
        return 0  # (the model's lists of Any values hold boxes: it has no native list[int] boxes)

    def pys_list_get_identity(self, l, i, kind):
        raise Fault("the model has no dynamic values")

    def pys_list_set_identity(self, l, i, v, box, kind):
        raise Fault("the model has no dynamic values")

    def pys_list_append_identity(self, l, v, box, kind):
        raise Fault("the model has no dynamic values")

    def pys_rt_dyn_type_error(self, m, s, x):
        # runtime.c's TypeErrors that name box x's type, formatted without allocating
        name = self.text(self.w(self.w(self.heap.of(x)) + 16))
        if m == 4:
            raise TypeError(f"descriptor '{s.text()}' for 'list' objects doesn't apply to a '{name}' object")
        raise TypeError(("object of type '{}' has no len()", "'{}' object is not subscriptable", "'{}' object does not support item assignment",
                         "'{}' object doesn't support item deletion", "", "iter() returned non-iterator of type '{}'",
                         "'{}' object is not iterable", "'{}' object is not an iterator", "'{}' object is not reversible")[m].format(name))

    def pys_rt_dyniter_new(self, o, reverse):
        it = self.heap.new(72, "scan", "dyniter")
        self.put(it, self.heap.of(o))
        self.put(it + 48, reverse)
        return self.heap.P(it)

    def pys_rt_dyntype_iter(self, which):
        return self.heap.P(self.dyntype(f"iter{which}"))

    def pys_rt_dyn_user_iter(self, o):
        raise Fault("the model has no classes")

    def pys_rt_dyn_user_next(self, o):
        raise Fault("the model has no classes")

    def pys_rt_dyn_user_len(self, o):
        raise Fault("the model has no classes")

    # ---- argument binding's errors name the callee and a key through the program's functions:
    # the model's are 1, whose callee is a str box of its name's text, and 2, a key's str()
    def pys_rt_dyn_call_text(self, convert, value):
        v = self.heap.of(value)
        if self.heap.of(convert) == 1:
            return self.heap.as_str(self.w(v + 8))
        if self.heap.of(convert) != 2:
            raise Fault("a call of no function the model has")
        return self.heap_str("None" if self.w(v) == self.dyntype("none") else str(self.dyn_value(value)))

    # ---- the parsing of numbers that stays in runtime.c: float() of a str (strtod)
    def pys_float_str(self, s):
        return float(s.text())

    # ---- Any's arithmetic: its boxes of floats and bools, and what stays in runtime.c, which the
    # model computes with CPython's own: float ** float, // and %, and round(x, n)
    def dyn_value(self, x):
        # the CPython value of an int's, a bool's or a float's box
        a = self.heap.of(x)
        t, v = self.w(a), self.w(a + 8)
        if t == self.dyntype("bigint"):
            return self.mpz_value(v)
        if t == self.dyntype("float"):
            return struct.unpack("<d", struct.pack("<q", v))[0]
        return bool(v) if t == self.dyntype("bool") else v

    def dyn_box(self, v):
        if isinstance(v, bool):
            return self.pys_rt_dyn_bool(int(v))
        if isinstance(v, float):
            return self.pys_dyn_float(v)
        if isinstance(v, tuple):
            return self.rt.dyn_pair(self.dyn_box(v[0]), self.dyn_box(v[1]))
        if -(1 << 63) <= v < (1 << 63):
            return self.pys_dyn_int(v)
        return self.pys_dyn_big(0, self.heap.P(self.new_mpz(v)))

    def pys_dyn_float(self, x):
        return self.new_box("float", struct.unpack("<q", struct.pack("<d", x))[0])

    def pys_rt_dyn_bool(self, b):
        return self.new_box("bool", 1 if b else 0)

    DYN_OPS = (operator.add, operator.sub, operator.mul, operator.truediv, operator.floordiv, operator.mod, operator.pow,
               operator.lshift, operator.rshift, operator.and_, operator.or_, operator.xor, divmod)

    def pys_fpow(self, a, b):
        r = a ** b
        if isinstance(r, complex):
            raise ValueError("math domain error")
        return r

    def pys_ffloordiv(self, a, b):
        return a // b

    def pys_rt_eh(self):
        return self.eh

    def pys_unwind_push(self, fn, arg):
        if self.heap.of(fn) not in self.heap.code:
            raise Fault(f"an unwind action at {self.heap.of(fn):#x}, which holds no function")
        self.unwind.append((self.heap.of(fn), arg))
        self.pushed += 1

    def pys_unwind_pop(self):
        if not self.unwind:
            raise Fault("pys_unwind_pop with no unwind action")
        self.unwind.pop()

    def unwind_to(self, mark):
        # what a try whose mark is mark runs when a raise reaches it: the actions since, the latest
        # first, each popped before it runs (runtime.c's unwind_to)
        while len(self.unwind) > mark:
            at, arg = self.unwind.pop()
            self.heap.code[at](arg)

    def pys_fmod(self, a, b):
        return a % b

    def pys_round_n(self, x, n):
        return round(x, n)

    NAMES = ("pys_alloc pys_alloc_atomic pys_rt_raw pys_rt_oom pys_rt_opt_in pys_rt_empty_list pys_rt_empty_atomic "
             "pys_rt_empty_inline pys_rt_empty_identity pys_rt_utf8_rows pys_rt_atomic_items pys_rt_list_box pys_rt_big_list "
             "pys_list_identity pys_rt_not_in_list pys_dyn_big pys_dyn_big_ptr "
             "pys_repr_enter pys_repr_leave pys_obj_eq pys_obj_cmp pys_obj_repr pys_str pys_str_float pys_rt_byte1 pys_rt_str0 pys_rt_ord_error "
             "pys_rt_printable pys_rt_mpz_digits pys_rt_mpz_cmp_float pys_rt_rec_deep pys_rt_digits_deep "
             "pys_rt_raise_args "
             "pys_rt_order_error pys_rt_eq_probe "
             "pys_mpz_hash pys_mpz_cmp pys_rt_set_keyerr pys_rt_dyn_set_key pys_rt_bkeyerr pys_rt_dict_lacks pys_rt_probe pys_rt_hash_str "
             "pys_big_box pys_rt_dict_keyerr pys_rt_keyeq_probe pys_rt_hash_generic_probe pys_dyn_role_isa "
             "pys_rt_dyntype_bigint pys_rt_dyntype_int pys_rt_dyntype_bool "
             "pys_dyn_int pys_dyn_ref pys_rt_dyntype_str pys_rt_dyntype_list pys_rt_dyntype_tuple "
             "pys_rt_dyntype_intlist pys_rt_dyn_none pys_rt_dyn_native pys_list_get_identity "
             "pys_list_set_identity pys_list_append_identity "
             "pys_rt_dyn_type_error pys_rt_dyniter_new pys_rt_dyntype_iter pys_rt_dyn_user_iter pys_rt_dyn_user_next pys_rt_dyn_user_len "
             "pys_rt_dyn_call_text "
             "pys_float_str "
             "pys_dyn_float pys_rt_dyntype_dict pys_rt_dyn_bool pys_fpow pys_ffloordiv pys_fmod pys_round_n "
             "pys_mpz_binop pys_mpz_unary pys_mpz_shift pys_mpz_pow pys_mpz_bit_length pys_mpz_from_int "
             "pys_mpz_from_str pys_mpz_str pys_rt_eh pys_unwind_push pys_unwind_pop").split()

    def install(self, module):
        # give module (runtime.py, loaded) these in place of its declarations
        self.rt = module
        self.heap.module = module
        for name in self.NAMES:
            if not hasattr(module, name):
                raise Fault(f"runtime.py declares no {name}")
            setattr(module, name, getattr(self, name))
