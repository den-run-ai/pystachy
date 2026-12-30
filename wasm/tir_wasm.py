"""Compile a typed-IR module's text to a WebAssembly module, without LLVM (wasm/README.md).

    tir_wasm.py MODULE.tir OUT.wasm

MODULE.tir is a module as tools/typed_ir_text.py prints a typed-after snapshot (`complete`). The
module written imports the shared runtime, runtime.wasm (wasm/build.sh runtime-wasm): its memory
(env.memory), the base of the block that the loader allocates for this module's data (env.data,
an i32 global), the runtime functions it calls (rt.SYMBOL) and the recursion state's address
(rt.pys_recursion_state). It exports its module code as `init`; wasm/run.mjs --runtime loads both.
Its custom section `pystachy.data` holds the data block's size, which the loader reads first.

Typed-IR values use WebAssembly locals of the corresponding machine type (i64, f64, or i32
for i1, i8, i32 and pointers). Recursion-counted functions reuse locals when SSA values of
the same type have disjoint lifetimes. Addressable slots and emitter state have dedicated locals.
A function's blocks are laid out in forward order inside nested blocks. Functions with a
backedge also have a dispatch loop: a backward branch sets the next block's index and
continues the loop, whose br_table dispatches it. A phi's values are assigned on each edge, all read first.

It lowers scalar code, runtime calls and exception handlers (wasm/README.md). Around each call that
may collect and then return, a frame on the reactor's stack keeps the live values that may be
references, where the collector's stack scan finds them (WASM_GUEST_ROOTS=0: none, and no collection).
Generators can suspend in code that requires no cleanup at a yield.
Dynamic dispatch still requires LLVM. For an unsupported operation it exits with status 3 after one
line `tir_wasm: refused: WHAT` on stderr, and wasm/build.sh then compiles the program through
LLVM. Run it as PYTHONPATH=. python3 wasm/tir_wasm.py, or compiled: PYSTACHY_PATH=. ./pystachy
build wasm/tir_wasm.py, from the repository root (it reads the compiler's RUNTIME table).
"""
import os
import struct
import sys

from src.pystachy_compiler.diagnostics import LINES
from src.pystachy_compiler.machine_ir import WORD_READS
from src.pystachy_compiler.specs import (CONTAINER_HEADERS, GENCLEAN, GENCMD, GENDONE, GENEXC, GENNAME, GENNEW, GENRET, GENRETP, GENRUN, GENSEND, GENSTATE,
                                         GENVAL, GENVALP, OP_TEMPS, RTRECORDS, RTSYM, RUNTIME, rt_record_offset)
from src.pystachy_compiler.utils import PhaseTimes, atomic_dict, atomic_list, generator_slots, is_tuple, lt, numeric_identity, rtll, rtsig, rtsym, tslots
from wasm.wasi_abi import LIBC_WRAPPERS

# runtime.c's records (RTRECORDS) as wasm32 lays them out: a pointer is four bytes
PTR = 4
LIST_ITEMS_AT = rt_record_offset("List", "a", PTR)
VTUPLE_ITEMS_AT = rt_record_offset("VTuple", "", PTR)  # (its items follow the record)
RECORD_REFS: dict[str, int] = {}  # each record's pointers, and its words
RECORD_WORDS: dict[str, int] = {}
for _name in RTRECORDS:
    RECORD_REFS[_name] = len([f for f in RTRECORDS[_name].split() if f.endswith("*")])
    RECORD_WORDS[_name] = len(RTRECORDS[_name].split()) - RECORD_REFS[_name]

I32 = 0x7F
I64 = 0x7E
F64 = 0x7C
VOID = 0x40

# The reactor handles the other recursion operations. In particular, a failed
# resume must finish the generator before raising on depth or stack exhaustion.
INLINE_RECURSION = ("recursion.depth", "recursion.restore", "recursion.enter")
# runtime entries the emitter writes as instructions: no import, no call, no collection
INLINE_RT = ("fabs", "memmove")
# icmp predicates on i32 operands as Wasm opcodes
I32_CMP = {"eq": 0x46, "ne": 0x47, "slt": 0x48, "ult": 0x49, "sgt": 0x4A, "ugt": 0x4B,
           "sle": 0x4C, "ule": 0x4D, "sge": 0x4E, "uge": 0x4F}
# typed-IR value types that never hold a reference (guest roots leave them out)
SCALARS = ("int", "bool", "float")
# Runtime entries that may collect only on their way to raising, never and then return: a function
# whose other calls cannot either needs no guest roots (rooted_functions). wasm/check_no_collect.py,
# which wasm/build.sh runtime-wasm runs, proves each against runtime.wasm's code.
RETURNS_UNCOLLECTED = (
    "ceil", "exc.in", "f2i", "fdiv", "ffloordiv", "floor", "floordiv", "fmod", "fpow", "idiv", "mod", "ord", "pow",
    "powmod", "round", "round_int", "shl", "shr",
    "exc.handled", "exc.restore", "try_mark",
    "dict.key", "dict.next", "dict.val", "list.clear", "list.del", "list.get", "list.pop", "list.reverse",
    "list.set", "range.has", "range.len", "set.key", "set.next", "vtuple.get",
    "str.contains", "str.count", "str.endswith", "str.find", "str.index", "str.rfind", "str.rindex",
    "str.startswith", "text.len", "text.ord_at",
    "m.acos", "m.acosh", "m.asin", "m.asinh", "m.atan", "m.atan2", "m.atanh", "m.cbrt", "m.copysign", "m.cos",
    "m.cosh", "m.degrees", "m.erf", "m.erfc", "m.exp", "m.exp2", "m.expm1", "m.fabs", "m.fmod", "m.gamma",
    "m.gcd", "m.hypot", "m.isclose", "m.isfinite", "m.isinf", "m.isnan", "m.isqrt", "m.ldexp", "m.lgamma",
    "m.log", "m.log10", "m.log1p", "m.log2", "m.pow", "m.radians", "m.remainder", "m.sin", "m.sinh", "m.sqrt",
    "m.tan", "m.tanh", "m.trunc",
)


# LLVM's ordered fcmp predicates and une, as WebAssembly's f64 comparisons
FCMP_OPS: dict[str, int] = {"oeq": 0x61, "une": 0x62, "olt": 0x63, "ogt": 0x64, "ole": 0x65, "oge": 0x66}
# scalar.bin's opcodes by LLVM type and operator (Emitter.binary)
BINARY_OPS: dict[str, dict[str, int]] = {
    "i64": {"add": 0x7C, "sub": 0x7D, "mul": 0x7E, "sdiv": 0x7F, "udiv": 0x80, "srem": 0x81, "urem": 0x82,
            "and": 0x83, "or": 0x84, "xor": 0x85, "shl": 0x86, "ashr": 0x87, "lshr": 0x88},
    "i32": {"add": 0x6A, "sub": 0x6B, "mul": 0x6C, "and": 0x71, "or": 0x72, "xor": 0x73, "shl": 0x74},
    "i1": {"and": 0x71, "or": 0x72, "xor": 0x73},
    "double": {"fadd": 0xA0, "fsub": 0xA1, "fmul": 0xA2, "fdiv": 0xA3, "fneg": 0x9A}}
# scalar.cast's code by "operator source destination" (Emitter.cast)
CAST_CODES: dict[str, list[int]] = {
    "zext i1 i64": [0xAD], "sext i1 i64": [],
    "zext i8 i64": [0x41, 0xFF, 0x01, 0x71, 0xAD],  # i64.extend_i32_u(x & 255)
    "trunc i64 i1": [0xA7, 0x41, 0x01, 0x71], "trunc i64 i8": [0xA7, 0x41, 0xFF, 0x01, 0x71],
    "trunc i64 i32": [0xA7], "zext i32 i64": [0xAD],
    "sitofp i64 double": [0xB9], "uitofp i1 double": [0xB8], "fptosi double i64": [0xFC, 0x06],
    "bitcast i64 double": [0xBF], "bitcast double i64": [0xBD],
    "ptrtoint ptr i64": [0xAD], "inttoptr i64 ptr": [0xA7],
}
# scalar.cmp's integer predicates as Python's operators, signed and unsigned
ICMP_OPERATORS: dict[str, str] = {"eq": "==", "ne": "!=", "slt": "<", "sle": "<=", "sgt": ">", "sge": ">="}
UCMP_OPERATORS: dict[str, str] = {"ult": "<", "ule": "<=", "ugt": ">", "uge": ">="}
# i64 and f64 comparisons by Python's operator (int_cmp, float_cmp)
SIGNED_CMP: dict[str, int] = {"==": 0x51, "!=": 0x52, "<": 0x53, ">": 0x55, "<=": 0x57, ">=": 0x59}
UNSIGNED_CMP: dict[str, int] = {"==": 0x51, "!=": 0x52, "<": 0x54, ">": 0x56, "<=": 0x58, ">=": 0x5A}
FLOAT_CMP: dict[str, int] = {"==": 0x61, "!=": 0x62, "<": 0x63, ">": 0x64, "<=": 0x65, ">=": 0x66}


def standard_eh() -> bool:
    encoding = os.getenv("WASM_EH", "legacy")
    if encoding not in ("legacy", "standard"):
        sys.stderr.write("WASM_EH must be legacy or standard\n")
        sys.exit(2)
    return encoding == "standard"


# the version of tools/typed_ir_text.py's module text (its TEXT_VERSION) that this emitter reads
TEXT_VERSION = "4"


class Refused(Exception):
    def __init__(self, what: str):
        super().__init__(what)
        self.what = what


# ---------- the module text ----------

class Operand:
    def __init__(self, t: str, v: str):
        self.t = t
        self.v = v


# What every Inst starts with, shared: most have no fields, no results or no kept values, and a list or
# dict of its own for each was three quarters of a module's bytes (by a count of a logging program's
# 85,000 instructions: 29 of 38 MiB). No code changes them in place (Emitter.module checks it): what
# adds a field or a target gives its Inst a dict or list of its own first (own_fields, frame_inst)
NO_NAMES: list[str] = []
NO_FIELDS: dict[str, str] = {}
NO_OPERANDS: list[Operand] = []


class Inst:
    def __init__(self, op: str):
        self.op = op
        self.res: list[str] = NO_NAMES
        self.operator = ""
        self.fields: dict[str, str] = NO_FIELDS
        self.args: list[Operand] = NO_OPERANDS
        self.targets: list[str] = NO_NAMES
        self.t = ""
        self.keep: list[str] = NO_NAMES   # the values a frame keeps during its call (Emitter.spill_sets)
        self.line = 0  # its source line, as diagnostics.LINES numbers lines (0: unknown)

    def own_fields(self) -> dict[str, str]:
        # its fields, to add one to: a dict of its own
        if len(self.fields) == 0:
            self.fields = {}
        return self.fields

    def is_invoke(self) -> bool:
        return len(self.targets) != 0 and self.op in ("rt", "call", "icall", "init", "gen.resume")


class Block:
    def __init__(self, label: str):
        self.label = label
        self.code: list[Inst] = []


class Func:
    def __init__(self, name: str):
        self.name = name
        self.ptypes: list[str] = []
        self.ret = ""
        self.attrs: dict[str, str] = {}
        self.slots: dict[str, str] = {}
        self.coroutine = False
        self.generator_exceptions: set[str] = set()
        self.tuple_offsets: dict[str, int] = {}
        self.tuple_words: dict[str, int] = {}
        self.frame_bytes = 0
        self.blocks: list[Block] = []
        self.cold: dict[str, str] = {}
        self.line = 0  # its def's line, which its prologue's calls report
        self.pyname = ""  # its Python name, which a traceback shows ("": none of its frames)

    def block_indices(self) -> dict[str, int]:
        labels: dict[str, int] = {}
        for idx in range(len(self.blocks)):
            label = self.blocks[idx].label
            if label in labels:
                raise Refused(f"duplicate block {label} in {self.name}")
            labels[label] = idx
        # Both suspension analysis and recursive local packing follow these edges.
        for block in self.blocks:
            for inst in block.code:
                if inst.op == "phi" and len(inst.args) != len(inst.targets):
                    raise Refused(f"phi in {block.label} with unequal input and predecessor counts")
                for target in inst.targets:
                    if target not in labels:
                        if inst.op == "phi":
                            raise Refused(f"phi in {block.label} from unknown block {target}")
                        raise Refused(f"branch to unknown block {target}")
                if inst.op == "check":
                    key = inst.fields.get("key", "") or inst.fields.get("message", "")
                    if key not in self.cold:
                        raise Refused(f"check without a cold block ({key})")
                    if self.cold[key] not in labels:
                        raise Refused(f"branch to unknown block {self.cold[key]}")
        return labels

    def add_slot(self, name: str, t: str, kind: int) -> None:
        if kind == 2:
            if not is_tuple(t) or not t.endswith("]"):
                raise Refused(f"frame slot {name} requires a fixed tuple, got {t}")
            self.tuple_offsets[name] = self.frame_bytes
            self.tuple_words[name] = tslots(t)
            self.frame_bytes += 8 * max(1, tslots(t))
        else:
            self.slots[name] = t


def live_after_blocks(fn: Func, labels: dict[str, int], numbers: dict[str, int], valued: list[bool], n: int) -> "LiveOut":
    # The values live after each block of fn, by number: the names numbers maps below n to a number
    # that valued marks (any other name is no value's)
    count = len(fn.blocks)
    uses: list[list[int]] = [[] for _ in range(count)]
    defs: list[list[int]] = [[] for _ in range(count)]
    successors: list[list[int]] = [[] for _ in range(count)]
    edge_uses: list[list[int]] = [[] for _ in range(count)]
    written_in = [-1] * n   # the block whose code so far writes each value
    read_in = [-1] * n      # the block whose uses list it
    for b in range(count):
        for i in fn.blocks[b].code:
            if i.op == "phi":
                # goto reads all phi inputs before assigning any destination.
                for j in range(len(i.args)):
                    v = numbers.get(i.args[j].v, -1)
                    if v >= 0 and valued[v]:
                        edge_uses[labels[i.targets[j]]].append(v)
            else:
                for arg in i.args:
                    v = numbers.get(arg.v, -1)
                    if v >= 0 and valued[v]:
                        if written_in[v] != b and read_in[v] != b:
                            read_in[v] = b
                            uses[b].append(v)
                for label in i.targets:
                    successors[b].append(labels[label])
                if i.op == "check":
                    key = i.fields.get("key", "") or i.fields.get("message", "")
                    successors[b].append(labels[fn.cold[key]])
            for name in i.res:
                v = numbers.get(name, -1)
                if v >= 0 and valued[v]:
                    if written_in[v] != b:
                        written_in[v] = b
                        defs[b].append(v)
    return live_after(uses, defs, edge_uses, successors, n)


def solve_liveness(uses: list[set[int]], defs: list[set[int]], successors: list[list[int]], live_out: list[set[int]]) -> None:
    # The least live_out with live_in[b] = uses[b] | (live_out[b] - defs[b]) and live_out[b] the
    # union of its successors' live_in, from each block's starting live_out (its phis' inputs).
    # The sets only grow: each round adds what is new in place, as a long function's thousands of
    # values made a fresh set per block and round most of the emitter's allocation.
    count = len(uses)
    live_in = [u.copy() for u in uses]
    for b in range(count):
        for v in live_out[b]:
            if v not in defs[b]:
                live_in[b].add(v)
    added: list[int] = []
    changed = True
    while changed:
        changed = False
        for b in range(count - 1, -1, -1):
            out = live_out[b]
            for succ in successors[b]:
                for v in live_in[succ]:
                    if v not in out:
                        out.add(v)
                        if v not in defs[b]:
                            added.append(v)
            for v in added:
                if v not in live_in[b]:
                    live_in[b].add(v)
                    changed = True
            added.clear()


LIVE_BITS = 32           # values per word of a liveness row (a word stays a small non-negative int)
LIVE_ROW_WORDS = 1 << 18   # the most words live_after's rows take for one function; past it, sets


class LiveOut:
    # The values live after each block (live_after): bit rows over order's values, width words a
    # block, or, where those would take too many words, a sorted list a block (width < 0)
    def __init__(self, order: list[int], width: int, rows: list[int], lists: list[list[int]]) -> None:
        self.order = order
        self.width = width
        self.rows = rows
        self.lists = lists

    def fill(self, b: int, out: list[int]) -> int:
        # block b's values, in increasing order, as out's first items (out keeps its storage): their count
        count = 0
        if self.width < 0:
            for v in self.lists[b]:
                count = put(out, count, v)
            return count
        at = b * self.width
        for k in range(self.width):
            word = self.rows[at + k]
            while word != 0:
                low = word & -word
                count = put(out, count, self.order[k * LIVE_BITS + low.bit_length() - 1])
                word -= low
        return count

    def members(self, b: int) -> list[int]:
        # block b's values, in increasing order
        out: list[int] = []
        self.fill(b, out)
        return out


def live_after(uses: list[list[int]], defs: list[list[int]], edge_uses: list[list[int]], successors: list[list[int]],
               n: int) -> LiveOut:
    # The values live after each block: the least solution of solve_liveness's equations for values
    # 0..n-1, where uses[b] are those block b reads before writing, defs[b] those it writes,
    # edge_uses[b] those its successors' phis read along its edges. It solves them on bit rows over
    # the values a block's edge can carry (a block's uses or edge uses: a value read only after its
    # block writes it is live within that block alone), allocating each row once, where sets grow;
    # sets where the rows would take more than LIVE_ROW_WORDS. A block's live_in, used | (live_out &
    # passed), is computed where a predecessor reads it, not kept
    count = len(uses)
    edge = [-1] * n   # each value's bit in a row, if it has one
    for b in range(count):
        for v in uses[b]:
            edge[v] = 0
        for v in edge_uses[b]:
            edge[v] = 0
    order: list[int] = []
    for v in range(n):
        if edge[v] == 0:
            edge[v] = len(order)
            order.append(v)
    width = (len(order) + LIVE_BITS - 1) // LIVE_BITS
    if count * width > LIVE_ROW_WORDS:
        sets_out = [set(e) for e in edge_uses]
        solve_liveness([set(u) for u in uses], [set(d) for d in defs], successors, sets_out)
        return LiveOut(order, -1, [], [sorted(live) for live in sets_out])
    full = (1 << LIVE_BITS) - 1
    used = [0] * (count * width)
    passed = [full] * (count * width)   # the bits a block passes from its end to its start: not its defs
    live_out = [0] * (count * width)
    for b in range(count):
        at = b * width
        for v in uses[b]:
            g = edge[v]
            used[at + g // LIVE_BITS] |= 1 << (g % LIVE_BITS)
        for v in defs[b]:
            g = edge[v]
            if g >= 0:
                passed[at + g // LIVE_BITS] &= full ^ (1 << (g % LIVE_BITS))
        for v in edge_uses[b]:
            g = edge[v]
            live_out[at + g // LIVE_BITS] |= 1 << (g % LIVE_BITS)
    changed = True
    while changed:
        changed = False
        for b in range(count - 1, -1, -1):
            at = b * width
            for succ in successors[b]:
                other = succ * width
                for k in range(width):
                    word = live_out[at + k] | used[other + k] | (live_out[other + k] & passed[other + k])
                    if word != live_out[at + k]:
                        live_out[at + k] = word
                        changed = True
    return LiveOut(order, width, live_out, [])


def put(out: list[int], count: int, v: int) -> int:
    # v as out's item count, of a list whose first count items are in use: their new count
    if count < len(out):
        out[count] = v
    else:
        out.append(v)
    return count + 1


class SparseSet:
    # a set of numbers below n whose add, discard and clear take constant time: its members are
    # items[:size], in no order, and where[v] is v's index there if v is one (Briggs and Torczon)
    def __init__(self, n: int):
        self.items = [0] * n
        self.where = [0] * n
        self.size = 0

    def has(self, v: int) -> bool:
        return self.where[v] < self.size and self.items[self.where[v]] == v

    def add(self, v: int) -> None:
        if not self.has(v):
            self.items[self.size] = v
            self.where[v] = self.size
            self.size += 1

    def discard(self, v: int) -> None:
        if self.has(v):
            last = self.items[self.size - 1]
            self.items[self.where[v]] = last
            self.where[last] = self.where[v]
            self.size -= 1

    def clear(self) -> None:
        self.size = 0


class BitSet:
    # a set of numbers below n as a bit row, whose members a scan reads in increasing order: a
    # summary row marks the row's words that are not zero, so that clear and a scan read those
    # words alone (and the summary's, a 1,024th of the numbers)
    def __init__(self, n: int):
        self.row = [0] * ((n + LIVE_BITS - 1) // LIVE_BITS)
        self.summary = [0] * ((len(self.row) + LIVE_BITS - 1) // LIVE_BITS)

    def has(self, v: int) -> bool:
        return (self.row[v // LIVE_BITS] >> (v % LIVE_BITS)) & 1 == 1

    def add(self, v: int) -> None:
        k = v // LIVE_BITS
        self.row[k] |= 1 << (v % LIVE_BITS)
        self.summary[k // LIVE_BITS] |= 1 << (k % LIVE_BITS)

    def discard(self, v: int) -> None:
        k = v // LIVE_BITS
        self.row[k] &= ((1 << LIVE_BITS) - 1) ^ (1 << (v % LIVE_BITS))
        if self.row[k] == 0:
            self.summary[k // LIVE_BITS] &= ((1 << LIVE_BITS) - 1) ^ (1 << (k % LIVE_BITS))

    def clear(self) -> None:
        for s in range(len(self.summary)):
            word = self.summary[s]
            while word != 0:
                low = word & -word
                word -= low
                self.row[s * LIVE_BITS + low.bit_length() - 1] = 0
            self.summary[s] = 0

    def next_member(self, v: int) -> int:
        # the least member from v on, else -1: its word, else the next word in use that the
        # summary names (a scan from next_member(0), allocating nothing)
        k = v // LIVE_BITS
        if k >= len(self.row):
            return -1
        word = self.row[k] >> (v % LIVE_BITS)
        if word != 0:
            return v + (word & -word).bit_length() - 1
        k += 1
        s = k // LIVE_BITS
        if s < len(self.summary):
            ahead = self.summary[s] >> (k % LIVE_BITS)
            if ahead != 0:
                k += (ahead & -ahead).bit_length() - 1
                return k * LIVE_BITS + (self.row[k] & -self.row[k]).bit_length() - 1
        s += 1
        while s < len(self.summary):
            if self.summary[s] != 0:
                k = s * LIVE_BITS + (self.summary[s] & -self.summary[s]).bit_length() - 1
                return k * LIVE_BITS + (self.row[k] & -self.row[k]).bit_length() - 1
            s += 1
        return -1


def reference_type(t: str) -> bool:
    # a type whose value is a pointer the collector may need: not a number, None or a machine scalar
    return t not in SCALARS and t != "None" and (not t.startswith("%") or t == "%ptr")


def register_colors(fn: Func, labels: dict[str, int], locals_: dict[str, int], types: list[int]) -> tuple[list[int], list[int]]:
    # Non-SSA locals (arguments, addressable slots and emitter state) own a register throughout
    # the call. SSA values of the same type may share a register if their lifetimes do not meet.
    count = len(fn.blocks)
    n = len(types)
    is_value = [False] * n   # (the SSA values' locals)
    for name in locals_:
        if temp_name(name) and name not in fn.slots:
            is_value[locals_[name]] = True
    live_out = live_after_blocks(fn, labels, locals_, is_value, n)
    # The values whose lifetimes meet, as pairs (firsts[k], seconds[k]) where the scan finds them,
    # repeats and all; the live values, scanned backwards from each block's end
    firsts: list[int] = []
    seconds: list[int] = []
    live = SparseSet(n)
    # (an instruction's values written and read, and a block's phis: the first nwritten, nread
    # and nphis of lists kept for the call, as clear() would let go of their storage)
    written: list[int] = []
    read: list[int] = []
    phis: list[int] = []
    marked = [-1] * n   # marked[v] == j: the jth instruction's read lists v
    scanned = 0
    outs: list[int] = []   # (a block's live_out, kept for the call)
    for b in range(count):
        live.clear()
        nouts = live_out.fill(b, outs)
        for x in range(nouts):
            live.add(outs[x])
        nphis = 0
        code = fn.blocks[b].code
        for j in range(len(code) - 1, -1, -1):
            inst = code[j]
            nwritten = 0
            for name in inst.res:
                v = locals_.get(name, -1)
                if v >= 0 and is_value[v]:
                    nwritten = put(written, nwritten, v)
            if inst.op == "phi":
                for x in range(nwritten):
                    nphis = put(phis, nphis, written[x])
                continue
            nread = 0
            scanned += 1
            for arg in inst.args:
                v = locals_.get(arg.v, -1)
                if v >= 0 and is_value[v] and marked[v] != scanned:
                    marked[v] = scanned
                    nread = put(read, nread, v)
            # An operation can write a result before its final operand read (e.g. vtuple.make).
            for x in range(nwritten):
                interfere(firsts, seconds, written[x], live, types)
                interfere_list(firsts, seconds, written[x], read, nread, types)
                interfere_list(firsts, seconds, written[x], written, nwritten, types)
            for x in range(nwritten):
                live.discard(written[x])
            for x in range(nread):
                live.add(read[x])
        for x in range(nphis):
            interfere(firsts, seconds, phis[x], live, types)
            interfere_list(firsts, seconds, phis[x], phis, nphis, types)

    # Each value's neighbours, without repeats: near[start[k]:end[k]] (k's run, compacted in place)
    start = [0] * (n + 1)
    for k in range(len(firsts)):
        start[firsts[k] + 1] += 1
        start[seconds[k] + 1] += 1
    for k in range(n):
        start[k + 1] += start[k]
    near = [0] * start[n]
    end = [0] * n
    for k in range(n):
        end[k] = start[k]
    for k in range(len(firsts)):
        near[end[firsts[k]]] = seconds[k]
        end[firsts[k]] += 1
        near[end[seconds[k]]] = firsts[k]
        end[seconds[k]] += 1
    seen = [-1] * n
    for k in range(n):
        at = start[k]
        for x in range(start[k], end[k]):
            if seen[near[x]] != k:
                seen[near[x]] = k
                near[at] = near[x]
                at += 1
        end[k] = at

    slots = [-1] * n
    packed: list[int] = []
    for k in range(n):
        if not is_value[k]:
            slots[k] = len(packed)
            packed.append(types[k])
    # Color the most constrained values first. Keep the original allocation order on ties: each
    # value's key, (most - its neighbours) * n + its number, sorts as (-its neighbours, its number)
    most = 0
    for k in range(n):
        if end[k] - start[k] > most:
            most = end[k] - start[k]
    order: list[int] = []
    for k in range(n):
        if is_value[k]:
            order.append((most - (end[k] - start[k])) * n + k)
    order.sort()
    colors: dict[int, list[int]] = {I32: [], I64: [], F64: []}
    # taken[slot] == k: a neighbor of k already holds slot (one list for all k, no set per value)
    taken = [-1] * len(packed)
    for key in order:
        k = key % n
        wt = types[k]
        for x in range(start[k], end[k]):
            if slots[near[x]] >= 0:
                taken[slots[near[x]]] = k
        for slot in colors[wt]:
            if taken[slot] != k:
                slots[k] = slot
                break
        if slots[k] < 0:
            slots[k] = len(packed)
            colors[wt].append(len(packed))
            packed.append(wt)
            taken.append(-1)
    return (slots, packed)


def temp_name(name: str) -> bool:
    # whether name is %t and digits, an SSA value's (as name.startswith("%t") and name[2:].isdigit(),
    # without the slice for the names that are)
    if len(name) < 3 or not name.startswith("%t"):
        return False
    for k in range(2, len(name)):
        c = name[k]
        if c < "0" or c > "9":
            return name[2:].isdigit()
    return True


def interfere(firsts: list[int], seconds: list[int], dst: int, live: SparseSet, types: list[int]) -> None:
    # (dst's register cannot be any of live's of its Wasm type)
    wt = types[dst]
    for k in range(live.size):
        src = live.items[k]
        if src != dst and types[src] == wt:
            firsts.append(dst)
            seconds.append(src)


def interfere_list(firsts: list[int], seconds: list[int], dst: int, others: list[int], count: int, types: list[int]) -> None:
    # (of others' first count)
    wt = types[dst]
    for k in range(count):
        src = others[k]
        if src != dst and types[src] == wt:
            firsts.append(dst)
            seconds.append(src)


class ClassDecl:
    def __init__(self, name: str):
        self.name = name
        self.ftypes: list[str] = []
        self.legacy_header = False
        self.nflag = 0
        self.nbox = 0


class Const:
    def __init__(self, name: str, kind: str):
        self.name = name
        self.kind = kind
        self.text = ""
        self.items: list[Operand] = []
        self.refs: list[str] = []


class Module:
    def __init__(self):
        self.attrs: dict[str, str] = {}
        self.consts: list[Const] = []
        self.globals: dict[str, str] = {}
        self.order: list[str] = []
        self.roots: list[str] = []
        self.classes: dict[str, ClassDecl] = {}
        self.objects: list[str] = []
        self.compared: dict[str, bool] = {}
        self.hashed: dict[str, bool] = {}
        # dynamic Any's comparisons through a class's own methods (Gen.one: @o.ne.<class>; Gen.xobj:
        # @o.x.<class>), which runtime.c reaches through pys_obj_cmp(-1 - id, ...)
        self.unequal: dict[str, bool] = {}
        self.crossed: dict[str, bool] = {}
        self.holes: dict[int, str] = {}
        self.keykinds: dict[str, str] = {}
        self.builtkinds: dict[str, str] = {}
        self.funcs: list[Func] = []
        self.plain_generators: dict[str, int] = {}
        self.files: list[str] = []  # the source files that a line's index names (lines section)
        self.rtdatas: list[str] = []   # the runtime's data the module names (RTDATA), imported by address

    def set_object_tables(self, objects: dict[str, int], compared: dict[str, bool], hashed: dict[str, bool]) -> None:
        # Descriptors hold the numeric ID, independent of declaration or attribute order.
        names = [""] * len(objects)
        for cls in objects:
            idx = objects[cls]
            # (a class, or a union of a class deriving from list or dict with other types, Gen.ocls)
            if cls == "" or (cls not in self.classes and not cls.startswith("union[")):
                raise Refused(f"unknown object dispatch class {cls}")
            if idx < 0 or idx >= len(names) or names[idx] != "":
                raise Refused("object dispatch IDs must be distinct and dense from zero")
            names[idx] = cls
        for cls in list(compared) + list(hashed):
            if cls not in objects:
                raise Refused(f"no object dispatch ID for {cls}")
        for cls in hashed:
            if cls not in self.classes:
                raise Refused(f"hash of object dispatch union {cls}")
        self.objects = names
        self.compared = compared
        self.hashed = hashed

    def set_dynamic_tables(self, unequal: dict[str, bool], crossed: dict[str, bool]) -> None:
        for cls in list(unequal) + list(crossed):
            if cls not in self.objects or cls not in self.classes:
                raise Refused(f"no object dispatch ID for {cls}")
        self.unequal = unequal
        self.crossed = crossed


def unquote(text: str, at: int) -> tuple[str, int]:
    # a JSON string at `at` (its opening quote): (its value, the position after it)
    out: list[str] = []
    j = at + 1
    while text[j] != '"':
        c = text[j]
        if c == "\\":
            e = text[j + 1]
            j += 2
            if e == "n":
                out.append("\n")
            elif e == "t":
                out.append("\t")
            elif e == "r":
                out.append("\r")
            elif e == "b":
                out.append("\b")
            elif e == "f":
                out.append("\f")
            elif e == "u":
                code = int(text[j:j + 4], 16)
                j += 4
                if 0xD800 <= code < 0xDC00 and text.startswith("\\u", j):
                    low = int(text[j + 2:j + 6], 16)
                    code = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00)
                    j += 6
                out.append(chr(code))
            elif e == '"' or e == "\\" or e == "/":
                out.append(e)
            else:
                raise Refused("invalid escape in quoted atom")
        else:
            out.append(c)
            j += 1
    return "".join(out), j + 1


def atom(text: str, at: int, stops: str) -> tuple[str, int]:
    # (the atom at `at`, the position after it), as tools/typed_ir_text.py's read_atom reads it
    if at < len(text) and text[at] == '"':
        return unquote(text, at)
    depth = 0
    end = at
    while end < len(text):
        c = text[end]
        if c == " " or c == '"' or c == "(" or c == ")" or c in stops:
            break
        if c == "[":
            depth += 1
        elif c == "]":
            if depth == 0:
                break
            depth -= 1
        elif c == "," and depth == 0:
            break
        end += 1
    return text[at:end], end


def operands(text: str, at: int) -> tuple[list[Operand], int]:
    # "(T V, T V)" from its "(" at `at`
    out: list[Operand] = []
    at += 1
    while True:
        t, at = atom(text, at, "")
        v, at = atom(text, at + 1, "")
        out.append(Operand(t, v))
        if text[at] == ")":
            return out, at + 1
        at += 2


def fields(text: str, at: int, end: int, const: Const | None = None) -> dict[str, str]:
    # NAME=VALUE ... (and bare flags, as NAME="1") between at and end
    out: dict[str, str] = {}
    while at < end:
        if text[at] == " ":
            at += 1
            continue
        k = at
        while k < end and text[k] != "=" and text[k] != " ":
            k += 1
        name = text[at:k]
        if name in ("objects", "compared", "hashed") and name in out:
            raise Refused(f"duplicate module attribute {name}")
        if k < end and text[k] == "=":
            if name == "items" and const is not None:
                const.items, at = operands(text, k + 1)
            elif text[k + 1] == "[":
                close = k + 1
                depth = 0
                while True:
                    if text[close] == '"':
                        _, close = unquote(text, close)
                        continue
                    if text[close] == "[":
                        depth += 1
                    elif text[close] == "]":
                        depth -= 1
                        if depth == 0:
                            break
                    close += 1
                out[name] = text[k + 1:close + 1]
                at = close + 1
            else:
                value, at = atom(text, k + 1, "")
                out[name] = value
        else:
            out[name] = "1"
            at = k
    return out


def instruction(text: str) -> Inst:
    at = 0
    res: list[str] = []
    eq = text.find(" = ")
    if text.startswith("%") or text.startswith("~"):
        for name in text[:eq].split(" "):
            res.append(name[1:] if name.startswith("~") else name)
        at = eq + 3
    k = at
    while k < len(text) and (text[k].isalpha() or text[k] == "."):
        k += 1
    ins = Inst(text[at:k])
    ins.res = res
    ins.fields = {}
    ins.targets = []
    at = k
    # an operator, bare, then NAME=VALUE fields
    while at < len(text) and text[at] == " " and not text.startswith(" (", at) and not text.startswith(" -> ", at) \
            and not text.startswith(" : ", at) and not text.startswith(" loc(", at):
        at += 1
        j = at
        while j < len(text) and (text[j].isalpha() or text[j] == "_"):
            j += 1
        if j > at and j < len(text) and text[j] == "=":
            name = text[at:j]
            value, at = atom(text, j + 1, "")
            ins.fields[name] = value
        else:
            ins.operator, at = atom(text, at, "")
    if at < len(text) and text[at] == "(":
        ins.args, at = operands(text, at)
    elif text.startswith(" (", at):
        ins.args, at = operands(text, at + 1)
    if text.startswith(" -> ", at):
        at += 4
        while True:
            label, at = atom(text, at, "")
            ins.targets.append(label)
            if not text.startswith(", ", at):
                break
            at += 2
    if text.startswith(" : ", at):
        ins.t, at = atom(text, at + 3, "")
    if text.startswith(" loc(", at):
        at = len(text)
    if at != len(text):
        raise Refused(f"unexpected text in {text!r}")
    return ins


def parse(text: str) -> Module:
    m = Module()
    fn = Func("")
    block = Block("")
    in_module = False
    in_function = False
    for raw in text.split("\n"):
        line = raw.strip()
        if line == "" or line.startswith(";"):
            continue
        if not in_module and not in_function and line.startswith("module ") and line.endswith("{"):
            m.attrs = fields(line, len("module "), len(line) - 1)
            in_module = True
        elif in_module and line == "}":
            in_module = False
        elif in_module:
            declaration(m, line)
        elif line.startswith("function ") and line.endswith("{"):
            fn = header(line)
            m.funcs.append(fn)
            in_function = True
        elif in_function and line == "}":
            in_function = False
        elif in_function and line.startswith("cold "):
            key, at = atom(line, 5, "")
            label, at = atom(line, at + 4, "")
            fn.cold[key] = label
        elif in_function and line.startswith("loop "):
            continue
        elif in_function and not raw.startswith("  "):
            label, at = atom(line, 0, ":")
            if line.startswith(": handler=", at):
                if "exceptions" not in m.attrs:
                    raise Refused(f"block {label} has a handler without module exceptions")
                # The region label may outlive an optimized-away landing. Finalized
                # calls carry their executable unwind edges in their own target lists.
                start = at + len(": handler=")
                try:
                    handler, end = atom(line, start, "")
                except (IndexError, ValueError):
                    raise Refused(f"invalid handler on block {label}") from None
                if not handler or end != len(line) or (line[start] != '"' and handler.count("[") != handler.count("]")):
                    raise Refused(f"invalid handler on block {label}")
            elif line[at:] != ":":
                raise Refused(f"unexpected text after block label {label}")
            block = Block(label)
            fn.blocks.append(block)
        elif in_function:
            ins = instruction(line)
            if ins.op == "slot":
                if len(fn.blocks) > 0:
                    raise Refused("a slot after the entry")
                fn.add_slot(ins.res[0], ins.t, int(ins.fields.get("kind", "0")))
            else:
                block.code.append(ins)
        else:
            raise Refused(f"unexpected line {line!r}")
    if "plain" in m.attrs:
        m.plain_generators = object_table(m.attrs["plain"], "plain")
    if "objects" in m.attrs or "compared" in m.attrs or "hashed" in m.attrs:
        objects = object_table(m.attrs.get("objects", "[]"), "objects")
        compared = {c: True for c in object_table(m.attrs.get("compared", "[]"), "compared")}
        hashed = {c: True for c in object_table(m.attrs.get("hashed", "[]"), "hashed")}
        m.set_object_tables(objects, compared, hashed)
    if "unequal" in m.attrs or "crossed" in m.attrs:
        unequal = {c: True for c in object_table(m.attrs.get("unequal", "[]"), "unequal")}
        crossed = {c: True for c in object_table(m.attrs.get("crossed", "[]"), "crossed")}
        m.set_dynamic_tables(unequal, crossed)
    return m


def object_table(text: str, key: str) -> dict[str, int]:
    # objects=[Name:ID ...], compared=[Name ...] and hashed=[Name ...].
    # The IR printer quotes class names containing spaces or punctuation.
    if not text.startswith("[") or not text.endswith("]"):
        raise Refused(f"invalid object dispatch table {key}")
    table: dict[str, int] = {}
    at = 1
    while at < len(text) - 1:
        name, at = atom(text, at, ":" if key == "objects" else "")
        if not name or name in table:
            raise Refused(f"empty or duplicate class name in {key}")
        idx = len(table)
        if key == "objects":
            if text[at] != ":":
                raise Refused(f"missing object dispatch ID for {name}")
            start = at + 1
            at = start
            while at < len(text) and "0" <= text[at] <= "9":
                at += 1
            digits = text[start:at]
            # A dense ID is smaller than even the text encoding the table.
            if digits == "" or len(digits) > len(str(len(text))) or (digits[0] == "0" and len(digits) > 1):
                raise Refused(f"invalid object dispatch ID for {name}")
            idx = int(digits)
        table[name] = idx
        if at != len(text) - 1:
            if text[at] != " " or at + 1 >= len(text) - 1:
                raise Refused(f"invalid separator in {key}")
            at += 1
    return table


def header(line: str) -> Func:
    at = len("function ")
    name, at = atom(line, at, "")
    fn = Func(name)
    at += 1
    while line[at] != ")":
        if line.startswith(", ", at):
            at += 2
        pname, at = atom(line, at, ":")
        t, at = atom(line, at + 2, "")
        fn.ptypes.append(t)
    fn.ret, at = atom(line, at + 5, "")
    if line.startswith(" coroutine", at):
        fn.coroutine = True
        at += len(" coroutine")
    fn.attrs = fields(line, at, len(line) - 1)
    return fn


def items_of(text: str) -> list[str]:
    # [A B C] as a list
    inner = text[1:len(text) - 1].strip()
    return [] if inner == "" else inner.split(" ")


def declaration(m: Module, line: str) -> None:
    sp = line.find(" ")
    keyword = line[:sp] if sp > 0 else line
    name, at = atom(line, sp + 1, "")
    if keyword == "const":
        c = Const(name, "")
        f = fields(line, at, len(line), c)
        c.kind = f.get("kind", "")
        c.text = f.get("text", "")
        if "refs" in f:
            c.refs = items_of(f["refs"])
        m.consts.append(c)
    elif keyword == "global":
        m.globals[name] = fields(line, at, len(line))["type"]
        m.order.append(name)
    elif keyword == "class":
        f = fields(line, at, len(line))
        cd = ClassDecl(name)
        if "fields" in f:
            for field, typ in typed_items(f["fields"]):
                if field in (" list.0", " dict.0") and typ == "str":
                    cd.legacy_header = True
                cd.ftypes.append(typ)
        cd.nflag = len(items_of(f["flags"])) if "flags" in f else 0
        cd.nbox = len(items_of(f["boxes"])) if "boxes" in f else 0
        m.classes[name] = cd
    elif keyword == "hole":
        f = fields(line, at, len(line))
        m.holes[int(name)] = f.get("type", "")
    elif keyword == "keykind":
        f = fields(line, at, len(line))
        m.keykinds[name] = f.get("kind", "")
        m.builtkinds[name] = f.get("built", "")
    elif keyword == "rtdata":
        m.rtdatas.append(name)
    elif keyword == "root":
        if not name or at != len(line):
            raise Refused("invalid global root declaration")
        m.roots.append(name)
    elif keyword == "runtime":
        return
    else:
        raise Refused(f"module declaration {keyword}")


def typed_items(text: str) -> list[tuple[str, str]]:
    # fields=[name:type " hidden":type ...] in layout order
    out: list[tuple[str, str]] = []
    at = 1
    while at < len(text) - 1:
        if text[at] == " ":
            at += 1
            continue
        field, at = atom(text, at, ":")
        t, at = atom(text, at + 1, "")
        out.append((field, t))
    return out


# ---------- WebAssembly encoding ----------

def uleb(out: bytearray, n: int) -> None:
    while True:
        b = n & 0x7F
        n = n >> 7
        if n == 0:
            out.append(b)
            return
        out.append(b | 0x80)


def remap_locals(code: bytearray, sites: list[int], nsites: int, remap: list[int], calls: list[int]) -> bytearray:
    # code with each local index renumbered: sites[s] (s even, below nsites, in increasing order) is
    # where local sites[s + 1]'s index starts, as uleb wrote it, and remap[k] is local k's new
    # number. Each of calls, an offset in code, moves with the bytes there. The code itself where no
    # index takes more bytes than before (what is written then never passes what is still to be
    # read: the bytes move back by d, those saved so far); else a copy
    grows = False
    for s in range(0, nsites, 2):
        if uleb_size(remap[sites[s + 1]]) > uleb_size(sites[s + 1]):
            grows = True
            break
    at = 0
    k = 0
    if grows:
        # (bytes copied one at a time: a slice per site made most of a function's allocation)
        out = bytearray()
        for s in range(0, nsites, 2):
            while k < len(calls) and calls[k] < sites[s]:
                calls[k] += len(out) - at
                k += 1
            for x in range(at, sites[s]):
                out.append(code[x])
            uleb(out, remap[sites[s + 1]])
            at = sites[s] + uleb_size(sites[s + 1])
        while k < len(calls):
            calls[k] += len(out) - at
            k += 1
        for x in range(at, len(code)):
            out.append(code[x])
        return out
    d = 0
    for s in range(0, nsites, 2):
        while k < len(calls) and calls[k] < sites[s]:
            calls[k] -= d
            k += 1
        if d > 0:
            for x in range(at, sites[s]):
                code[x - d] = code[x]
        w = uleb_put(code, sites[s] - d, remap[sites[s + 1]])
        at = sites[s] + uleb_size(sites[s + 1])
        d = at - w
    while k < len(calls):
        calls[k] -= d
        k += 1
    if d > 0:
        for x in range(at, len(code)):
            code[x - d] = code[x]
        del code[len(code) - d:]
    return code


def uleb_put(out: bytearray, at: int, n: int) -> int:
    # n's bytes as uleb writes them, over out's from at: the index past them
    while True:
        b = n & 0x7F
        n = n >> 7
        if n == 0:
            out[at] = b
            return at + 1
        out[at] = b | 0x80
        at += 1


def uleb_size(n: int) -> int:
    # the bytes uleb writes for n
    size = 1
    while n >= 0x80:
        n = n >> 7
        size += 1
    return size


def sleb(out: bytearray, n: int) -> None:
    while True:
        b = n & 0x7F
        n = n >> 7
        if (n == 0 and b & 0x40 == 0) or (n == -1 and b & 0x40 != 0):
            out.append(b)
            return
        out.append(b | 0x80)


def name_bytes(out: bytearray, s: str) -> None:
    b = s.encode("utf-8")
    uleb(out, len(b))
    out.extend(b)


def word(out: bytearray, v: int) -> None:
    # a little-endian 32-bit word
    for k in range(4):
        out.append((v >> (8 * k)) & 0xFF)


def section(out: bytearray, sid: int, body: bytearray) -> None:
    out.append(sid)
    uleb(out, len(body))
    out.extend(body)


def wasm_type(ll: str) -> int:
    # the WebAssembly type of an LLVM type, as llc's wasm32 lowering gives it
    if ll == "i64":
        return I64
    if ll == "double":
        return F64
    if ll == "ptr" or ll == "i1" or ll == "i8" or ll == "i32":
        return I32
    raise Refused(f"values of LLVM type {ll}")


# A promoting int (python-int, int+): {i64 lo, ptr hi}, a 64-bit value or, with hi set, a wide one.
# Its value is two locals, %v (lo) and %v.hi (hi, a reference the collector must see); calls pass
# and return both, its memory holds lo at 0 and hi at 8, and the runtime returns one through a
# pointer to a 16-byte result (wasm32's C ABI for a struct, which the emitter's frame holds)
BIG = "int+"
BIG_LL = "{i64, ptr}"
HI = ".hi"
COLLECTING = "program.wasm.collector"   # (PhaseTimes: the safe points' time, where the Wasm build collects)
SRET = "%wasm.sret"
BIG_ROOT = "getelementptr inbounds ({i64, ptr}, ptr "   # (a promoting int global's hi word, a root)
BIG_ROOT_END = ", i32 0, i32 1)"


def wasm_types(t: str) -> list[int]:
    # the WebAssembly values that carry a typed-IR value of type t
    if t == BIG:
        return [I64, I32]
    return [wasm_type(value_ll(t))]


def size_align(ll: str) -> tuple[int, int]:
    # the bytes and alignment of an LLVM type in wasm32's memory
    if ll == BIG_LL:
        return 16, 8
    size = access(ll)[3]
    return size, size


def value_ll(t: str) -> str:
    # the LLVM type of a typed-IR value of type t (None as a value: a null pointer)
    return "ptr" if t == "None" else "ptr" if t.startswith("&") else lt(t)


# memory access of an LLVM type: (load opcode, store opcode, log2 of its alignment, size)
def access(ll: str) -> tuple[int, int, int, int]:
    if ll == "i64":
        return 0x29, 0x37, 3, 8
    if ll == "double":
        return 0x2B, 0x39, 3, 8
    if ll == "ptr" or ll == "i32":
        return 0x28, 0x36, 2, 4
    if ll == "i1" or ll == "i8":
        return 0x2D, 0x3A, 0, 1
    raise Refused(f"memory of LLVM type {ll}")


class Types:
    def __init__(self):
        self.sigs: list[str] = []
        self.index: dict[str, int] = {}

    def of(self, params: list[int], results: list[int]) -> int:
        key = ",".join([str(p) for p in params]) + ">" + ",".join([str(r) for r in results])
        if key not in self.index:
            self.index[key] = len(self.sigs)
            self.sigs.append(key)
        return self.index[key]

    def encode(self) -> bytearray:
        out = bytearray()
        uleb(out, len(self.sigs))
        for key in self.sigs:
            ps, rs = key.split(">")[0], key.split(">")[1]
            out.append(0x60)
            plist: list[str] = [] if ps == "" else ps.split(",")
            rlist: list[str] = [] if rs == "" else rs.split(",")
            uleb(out, len(plist))
            for p in plist:
                out.append(int(p))
            uleb(out, len(rlist))
            for r in rlist:
                out.append(int(r))
        return out


class Import:
    def __init__(self, sym: str, ll: list[str], typ: int):
        self.sym = sym
        self.ll = ll
        self.typ = typ
        self.sret = ll[0] == BIG_LL   # (its result through a pointer, its first parameter)


# The public promise starts at the handle. Its optional send and throw slots
# precede the private resume label, function-table index, source slots and spills.
def promise_words(m: Module) -> int:
    # (as lowering's promise_slots: send and throw's words, a promoting int's hi words GENVALP and
    # GENRETP, and in a module with dynamic values a yielded number's identity box after them)
    return generator_slots("protocol" in m.attrs, "promoting" in m.attrs, "dynamic" in m.attrs)


def identity_word(m: Module) -> int:
    # the promise's word that holds a yielded number's identity box (-1: none)
    return generator_slots("protocol" in m.attrs, "promoting" in m.attrs, False) if "dynamic" in m.attrs else -1


def frame_inst(op: str, args: list[Operand], result: str = "", t: str = "") -> Inst:
    i = Inst(op)
    i.args = args
    i.fields = {}
    i.targets = []
    i.t = t
    if result:
        i.res = [result]
    return i


def frame_address(block: Block, name: str, word: int) -> None:
    addr = frame_inst("mach.addr", [Operand("%ptr", "%wasm.frame"), Operand("int", str(word))], name, "%ptr")
    addr.fields["element"] = "int"
    block.code.append(addr)


def frame_store(block: Block, address: str, value: Operand) -> None:
    block.code.append(frame_inst("mach.store", [Operand("%ptr", address), value]))


def frame_addresses(block: Block, fn: Func, promise: int, m: Module) -> None:
    words = [("%wasm.value", GENVAL), ("%wasm.return", GENRET), ("%wasm.state", GENSTATE),
             ("%wasm.name", GENNAME), ("%wasm.pc", promise), ("%wasm.target", promise + 1)]
    if "promoting" in m.attrs:
        words += [("%wasm.value.hi", GENVALP), ("%wasm.return.hi", GENRETP)]
    if identity_word(m) >= 0:
        words.append(("%wasm.identity", identity_word(m)))
    for name, index in words:
        frame_address(block, name, index)
    at = promise + 2
    for slot in fn.slots:
        frame_address(block, slot, at)
        at += 2 if fn.slots[slot] == BIG else 1  # (a promoting int's two words)


def spill_type(i: Inst, index: int) -> str:
    # Private LLVM intermediates have no guest value. A runtime bool result uses its
    # declared i64 ABI, whereas the overflow flag and ordinary bool results use i32.
    if index in OP_TEMPS.get(i.op, []) or not i.t:
        raise Refused(f"generator suspension uses an untyped result of {i.op}")
    ll = value_ll("bool" if i.op == "ovf" and index == 2 else i.t)
    if i.op == "rt":
        key = i.fields.get("entry", "")
        if key in RUNTIME:
            ll = rtll(rtsig(key)[0])
    wt = wasm_type(ll)
    if wt == I64:
        # (a packed slot, which may hold a reference, stays a word the collector sees: %slot)
        return "int" if i.t in SCALARS or i.op == "ovf" else "%slot"
    return "float" if wt == F64 else "%i32"


def generator_spills(fn: Func, labels: dict[str, int]) -> dict[str, list[Operand]]:
    values: dict[str, int] = {}
    definitions: list[tuple[str, Inst, int]] = []
    for block in fn.blocks:
        for i in block.code:
            for k in range(len(i.res)):
                name = i.res[k]
                values[name] = len(definitions)
                definitions.append((name, i, k))
    live = live_after_blocks(fn, labels, values, [True] * len(definitions), len(definitions))
    spills: dict[str, list[Operand]] = {}
    for b in range(len(fn.blocks)):
        block = fn.blocks[b]
        for i in block.code:
            if i.op in ("gen.start", "gen.yield"):
                if i is not block.code[-1] or len(i.targets) != 1 or (i.op == "gen.start" and b != 0):
                    raise Refused(f"generator suspension edge in {fn.name}")
                spills[block.label] = []
                for index in live.members(b):
                    name, definition, k = definitions[index]
                    spills[block.label].append(Operand(spill_type(definition, k), name))
            if b and any(arg.v.startswith("%a") and arg.v[2:].isdigit() for arg in i.args):
                raise Refused(f"generator argument live across suspension in {fn.name}")
    return spills


def release_generator_frame(block: Block, m: Module, start: int, end: int) -> None:
    # A generator that finishes or is dropped holds none of its objects, as lowering's
    # release_frame: the value it yielded last (a promoting int's word and a number's identity box
    # too), the value sent and exception thrown into it last, and its frame's words from start to
    # end, its slots and the values it saved there
    frame_store(block, "%wasm.value", Operand("int", "0"))
    if "promoting" in m.attrs:
        frame_store(block, "%wasm.value.hi", Operand("int", "0"))
    if identity_word(m) >= 0:
        frame_store(block, "%wasm.identity", Operand("int", "0"))
    if "protocol" in m.attrs:
        for word in [GENSEND, GENEXC]:
            address = f"%wasm.release.{block.label}.{word}"
            frame_address(block, address, word)
            frame_store(block, address, Operand("int", "0"))
    for word in range(start, end):
        address = f"%wasm.release.{block.label}.{word}"
        frame_address(block, address, word)
        frame_store(block, address, Operand("int", "0"))


def save_generator_position(block: Block, saved: list[Operand], words: dict[str, int], position: int) -> None:
    for value in saved:
        address = "%wasm.spill." + value.v
        frame_address(block, address, words[value.v])
        frame_store(block, address, value)
    frame_store(block, "%wasm.pc", Operand("int", str(position)))


def walk_set_tuples(fn: Func, labels: dict[str, int], block: Block, entered: dict[str, bool],
                    out: list[int], states: list[dict[str, bool]]) -> bool:
    # One pass of tuples_set_since_resume over block, entered with the tuples in entered set:
    # whether each read in it finds its tuple set, and in out and states each edge it leaves by
    # with the tuples set there.
    stored: dict[str, dict[int, bool]] = {}
    for i in block.code:
        for j in range(len(i.args)):
            name = i.args[j].v
            if name not in fn.tuple_offsets:
                continue
            whole = fn.tuple_words[name] == 1
            if j == 0 and (i.op == "tuple.store" or (i.op == "mem.store" and whole)):
                if name not in stored:
                    stored[name] = {}
                stored[name][int(i.fields.get("index", "0"))] = True
            elif i.op not in ("tuple.load", "call", "icall", "rt") and not (i.op == "mem.load" and j == 0 and whole):
                return False
            elif name not in entered and (name not in stored or len(stored[name]) < fn.tuple_words[name]):
                return False
        if i.op == "phi":
            continue
        successors = list(i.targets)
        if i.op == "check":
            successors.append(fn.cold[i.fields.get("key", "") or i.fields.get("message", "")])
        for label in successors:
            state: dict[str, bool] = {}
            if i.op != "gen.start" and i.op != "gen.yield":
                for name in entered:
                    state[name] = True
                for name in stored:
                    if len(stored[name]) == fn.tuple_words[name]:
                        state[name] = True
            out.append(labels[label])
            states.append(state)
    return True


def tuples_set_since_resume(fn: Func, labels: dict[str, int]) -> bool:
    # Whether each read of one of fn's stack tuples (a call's argument, tuple.load) finds every
    # word of it stored since the generator last resumed, on each path to the read, and nothing
    # else takes its address: then no tuple's contents outlive a suspension, and each activation
    # keeps its tuples on its own linear-memory stack. There pys_on_stack sees them, so a callee
    # that keeps one copies it (Gen.keep_stack), as it would not for a heap frame's tuple that the
    # next resume overwrites. A one-word tuple may also be stored and read whole (mem.store,
    # mem.load): the hole that a call with a dynamic result writes an identity box to, set before
    # the call and read after it, in the block the call's normal edge enters when it ends its
    # block (a call in a try). The tuples set where a block is entered are those every edge into
    # it carries: none across a suspension (gen.start, gen.yield), and none where no edge reaches.
    count = len(fn.blocks)
    reached = [False for _ in range(count)]
    entered: list[dict[str, bool]] = [{} for _ in range(count)]
    reached[0] = True
    changed = True
    while changed:
        changed = False
        for b in range(count):
            if not reached[b]:
                continue
            out: list[int] = []
            states: list[dict[str, bool]] = []
            # (entered only loses tuples, so a read that fails here fails for the final sets too)
            if not walk_set_tuples(fn, labels, fn.blocks[b], entered[b], out, states):
                return False
            for k in range(len(out)):
                s = out[k]
                if not reached[s]:
                    reached[s] = True
                    entered[s] = states[k]
                    changed = True
                    continue
                kept: dict[str, bool] = {}
                for name in entered[s]:
                    if name in states[k]:
                        kept[name] = True
                if len(kept) < len(entered[s]):
                    entered[s] = kept
                    changed = True
    for b in range(count):
        if not reached[b] and not walk_set_tuples(fn, labels, fn.blocks[b], {}, [], []):
            return False
    return True


def split_generator(fn: Func, resume: Func, target_slot: str, m: Module) -> Func:
    labels = fn.block_indices()
    if not fn.blocks or not fn.blocks[0].code or not tuples_set_since_resume(fn, labels):
        raise Refused(f"generator frame or entry in {fn.name}")
    entry = fn.blocks[0]
    start = entry.code[-1]
    if start.op != "gen.start" or len(start.args) != 1 or len(start.targets) != 1:
        raise Refused(f"generator initial suspension in {fn.name}")
    spills = generator_spills(fn, labels)
    promise = promise_words(m)
    first_spill = promise + 2 + sum([2 if fn.slots[slot] == BIG else 1 for slot in fn.slots])
    words: dict[str, int] = {}
    for saved in spills.values():
        for value in saved:
            if value.v not in words:
                words[value.v] = first_spill + len(words)

    constructor = Func(fn.name)
    constructor.ptypes = fn.ptypes
    constructor.ret = fn.ret
    constructor.attrs = fn.attrs
    for part in (constructor, resume):
        part.tuple_offsets = fn.tuple_offsets
        part.tuple_words = fn.tuple_words
        part.frame_bytes = fn.frame_bytes
    init = Block(entry.label)
    constructor.blocks = [init]
    size = 8 * (first_spill + len(words))
    alloc = frame_inst("rt", [Operand("int", str(size))], "%wasm.frame", "%ptr")
    alloc.fields["entry"] = "alloc"
    init.code.append(alloc)
    frame_addresses(init, fn, promise, m)
    init.code.extend(entry.code[:-1])
    frame_store(init, "%wasm.name", start.args[0])
    if "protocol" in m.attrs:
        frame_store(init, "%wasm.state", Operand("int", str(GENNEW)))

    resume.ret = "None"
    resume.ptypes = ["%ptr"]
    resume.cold = fn.cold
    resume.generator_exceptions = {slot for slot in fn.slots if fn.slots[slot] == "exc"}
    dispatch = Block(entry.label)
    resume.blocks.append(dispatch)
    dispatch.code.append(frame_inst("cast", [Operand("%ptr", "%a0")], "%wasm.frame", "%ptr"))
    frame_addresses(dispatch, fn, promise, m)
    dispatch.code.append(frame_inst("mach.load", [Operand("%ptr", "%wasm.pc")], "%wasm.position", "int"))
    switch = frame_inst("switch", [Operand("int", "%wasm.position")])
    switch.targets = ["wasm.invalid.position"]
    dispatch.code.append(switch)
    # Resume edges with phi inputs or saved registers need their own predecessor.
    # A plain edge can still dispatch straight to its original successor.
    edges: dict[str, str] = {}
    positions: dict[str, int] = {}
    for block in fn.blocks:
        if block.label not in spills:
            continue
        target = block.code[-1].targets[0]
        saved = spills[block.label]
        position = labels[target]
        if position == 0:
            raise Refused(f"generator resumed at its entry in {fn.name}")  # (0: its release, below)
        if saved or any(i.op == "phi" for i in fn.blocks[position].code):
            position = len(fn.blocks) + labels[block.label]
            edge = Block(f"wasm.resume.edge.{position}")
            edges[block.label] = edge.label
            for value in saved:
                address = "%wasm.spill." + value.v
                frame_address(edge, address, words[value.v])
                edge.code.append(frame_inst("mach.load", [Operand("%ptr", address)], value.v, value.t))
                frame_store(edge, address, Operand("int", "0"))
            jump = frame_inst("br", [])
            jump.targets = [target]
            edge.code.append(jump)
            resume.blocks.append(edge)
            target = edge.label
        positions[block.label] = position
        if target not in switch.targets:
            switch.args.append(Operand("int", str(position)))
            switch.targets.append(target)
    # Save constructor temporaries before returning the handle for its first resume.
    save_generator_position(init, spills[entry.label], words, positions[entry.label])
    init.code.append(frame_inst("mach.load", [Operand("%ptr", target_slot)], "%wasm.function", "%ptr"))
    frame_store(init, "%wasm.target", Operand("%ptr", "%wasm.function"))
    init.code.append(frame_inst("ret", [Operand(fn.ret, "%wasm.frame")]))

    for block in fn.blocks[1:]:
        out = Block(block.label)
        resume.blocks.append(out)
        for i in block.code:
            if i.op == "gen.yield":
                # (as lowering's gen.yield: a promoting int's hi word, then a number's identity box)
                if len(i.args) > 3 or (len(i.args) >= 2 and "promoting" not in m.attrs and (len(i.args) == 2 or i.args[1].v != "null")) \
                        or (len(i.args) == 3 and identity_word(m) < 0):
                    raise Refused(f"generator yield with an extended promise in {fn.name}")
                frame_store(out, "%wasm.value", i.args[0])
                if len(i.args) >= 2 and "promoting" in m.attrs:
                    frame_store(out, "%wasm.value.hi", i.args[1])
                if len(i.args) == 3:
                    frame_store(out, "%wasm.identity", i.args[2])
                save_generator_position(out, spills[block.label], words, positions[block.label])
                # (GENCLEAN where closing it here runs its code: generator_drops)
                frame_store(out, "%wasm.state", Operand("int", i.fields.get("cleanup", "0")))
                out.code.append(frame_inst("ret", []))
            elif i.op == "gen.ret":
                if len(i.args) > 2 or (len(i.args) == 2 and "promoting" not in m.attrs):
                    raise Refused(f"extended generator return in {fn.name}")
                if i.args:
                    frame_store(out, "%wasm.return", i.args[0])
                elif fn.attrs.get("gret", "") == "dyn":
                    # (a bare return in an Any return channel: None's box, as lowering stores it)
                    frame_store(out, "%wasm.return", Operand("dyn", "@pys_dyn_none_box"))
                if len(i.args) == 2:
                    frame_store(out, "%wasm.return.hi", i.args[1])
                frame_store(out, "%wasm.state", Operand("int", str(GENDONE)))
                release_generator_frame(out, m, promise + 2, first_spill + len(words))
                out.code.append(frame_inst("ret", []))
            elif i.op in ("raise", "throw") and i.fields.get("finished", "0") != "0":
                # (one that leaves its landing: it has finished, as at gen.ret)
                release_generator_frame(out, m, promise + 2, first_spill + len(words))
                out.code.append(i)
            elif i.op == "gen.promise" and not i.args:
                out.code.append(frame_inst("cast", [Operand("%ptr", "%wasm.frame")], i.res[0], "%ptr"))
            elif i.op == "phi":
                phi = frame_inst("phi", i.args, i.res[0], i.t)
                phi.targets = [edges.get(pred, pred) for pred in i.targets]
                out.code.append(phi)
            else:
                out.code.append(i)
    invalid = Block("wasm.invalid.position")
    invalid.code.append(frame_inst("unreachable", []))
    resume.blocks.append(invalid)
    # Position 0, which no resume edge takes: a dropped or closed generator (gen.drop) is resumed
    # there to release its frame, as lowering's coro.release does
    release = Block("wasm.release")
    release_generator_frame(release, m, promise + 2, first_spill + len(words))
    release.code.append(frame_inst("ret", []))
    resume.blocks.append(release)
    switch.args.append(Operand("int", "0"))
    switch.targets.append(release.label)
    return constructor


def generator_functions(m: Module, targets: dict[str, str], handles: set[str]) -> list[Func]:
    functions: list[Func] = []
    for fn in m.funcs:
        if fn.coroutine:
            resume = Func("@wasm.resume." + fn.name)
            slot = "@wasm.resume.address." + fn.name
            targets[slot] = resume.name
            handles.add(fn.ret)
            constructor = split_generator(fn, resume, slot, m)
            constructor.line = fn.line
            resume.line = fn.line
            constructor.pyname = fn.pyname
            resume.pyname = fn.pyname
            functions.append(constructor)
            functions.append(resume)
        else:
            functions.append(fn)
    if handles:
        functions.extend(generator_drops(m, functions))
    return functions


def generator_drops(m: Module, functions: list[Func]) -> list[Func]:
    # Where a generator can be suspended at a yield whose closing runs its code (cleanup=1: in a
    # try, a with block, a yield from or a loop of its own), every gen.drop becomes a call of
    # pys.gen.drop's or pys.gen.drop.counted's Wasm helper (lower_module.gen_gen_module), which
    # reads the generator's state: generators of one handle type need not share their cleanup.
    # Elsewhere no generator's state is ever GENCLEAN, and a drop marks it finished.
    handle = ""
    for fn in m.funcs:
        if fn.coroutine and any(i.op == "gen.yield" and i.fields.get("cleanup", "0") != "0"
                                for b in fn.blocks for i in b.code):
            handle = fn.ret
            break
    if handle == "":
        return []
    helpers: dict[str, bool] = {}
    for fn in functions:
        for block in fn.blocks:
            for k in range(len(block.code)):
                i = block.code[k]
                if i.op == "gen.drop" and len(i.args) == 1:
                    # (a generator whose body can recur, Gen.recursionscope: its cleanup counts as a frame)
                    counted = i.args[0].t not in m.plain_generators
                    name = "@wasm.gen.drop.counted" if counted else "@wasm.gen.drop"
                    helpers[name] = counted
                    call = frame_inst("call", [Operand(handle, i.args[0].v)], "", "None")
                    call.fields["callee"] = name
                    call.line = i.line
                    block.code[k] = call
    return [drop_function(name, handle, helpers[name], m) for name in sorted(helpers)]


def drop_block(fn: Func, label: str) -> Block:
    b = Block(label)
    fn.blocks.append(b)
    return b


def drop_word(b: Block, result: str, index: int) -> Operand:
    # the address of the promise's word index (a generator's handle is its promise)
    address = frame_inst("mach.addr", [Operand("%ptr", "%a0"), Operand("int", str(index))], result, "%ptr")
    address.fields["element"] = "int"
    b.code.append(address)
    return Operand("%ptr", result)


def drop_runtime(b: Block, key: str, args: list[Operand], result: str, t: str, targets: list[str]) -> Operand:
    i = frame_inst("rt", args, result, t)
    i.fields["entry"] = key
    i.targets = targets
    b.code.append(i)
    return Operand(t, result)


def drop_branch(b: Block, value: Operand, expected: int, yes: str, no: str) -> None:
    test = frame_inst("num.cmp", [value, Operand("int", str(expected))], value.v + ".is", "bool")
    test.operator = "=="
    b.code.append(test)
    cbr = frame_inst("cbr", [Operand("bool", value.v + ".is")])
    cbr.targets = [yes, no]
    b.code.append(cbr)


def drop_jump(b: Block, target: str) -> None:
    br = frame_inst("br", [])
    br.targets = [target]
    b.code.append(br)


def drop_function(name: str, handle: str, counted: bool, m: Module) -> Func:
    # pys.gen.drop: a generator suspended where closing it runs code of its (GENCLEAN) is resumed
    # with the close command, which raises GeneratorExit at its yield; its landing block reports
    # anything else it raises, and a yield after GeneratorExit is reported here (pys_gen_ignored).
    # Counted, the resume enters a recursion frame, and a RecursionError there, like an exception
    # that cleanup lets out, is reported as unraisable with the depth restored. Either way the
    # generator ends finished, as close() leaves it.
    if counted and "exceptions" not in m.attrs:
        raise Refused(f"counted generator drop without exceptions ({handle})")
    fn = Func(name)
    fn.ptypes = [handle]
    fn.ret = "None"
    entry = drop_block(fn, "entry")
    state = drop_word(entry, "%wasm.state", GENSTATE)
    entry.code.append(frame_inst("mach.load", [state], "%wasm.s", "int"))
    drop_branch(entry, Operand("int", "%wasm.s"), GENCLEAN, "close", "done")
    close = drop_block(fn, "close")
    base = Operand("int", "0")
    mark = Operand("int", "0")
    if counted:
        base = drop_runtime(close, "recursion.depth", [], "%wasm.base", "int", [])
        mark = drop_runtime(close, "try_mark", [], "%wasm.mark", "int", [])
    handled = drop_runtime(close, "exc.handled", [], "%wasm.handled", "exc", [])
    close.code.append(frame_inst("mach.store", [drop_word(close, "%wasm.command", GENCMD), Operand("int", "1")]))
    resume = close
    if counted:
        fn.add_slot("%wasm.caught", "exc", 0)
        drop_runtime(close, "recursion.enter", [], "%wasm.depth", "int", ["resume", "failed"])
        resume = drop_block(fn, "resume")
    resume.code.append(frame_inst("mach.store", [state, Operand("int", str(GENRUN))]))
    call = frame_inst("gen.resume", [Operand(handle, "%a0")])
    resume.code.append(call)
    resumed = resume
    if counted:
        call.targets = ["resumed", "failed"]
        resumed = drop_block(fn, "resumed")
        drop_runtime(resumed, "recursion.restore", [base], "", "None", [])
    drop_runtime(resumed, "exc.restore", [handled], "", "None", [])
    resumed.code.append(frame_inst("mach.load", [state], "%wasm.after", "int"))
    drop_branch(resumed, Operand("int", "%wasm.after"), GENDONE, "done", "ignored")
    ignored = drop_block(fn, "ignored")
    ignored.code.append(frame_inst("mach.load", [drop_word(ignored, "%wasm.name", GENNAME)], "%wasm.qualname", "str"))
    drop_runtime(ignored, "gen.ignored", [Operand("str", "%wasm.qualname"), Operand("%ptr", "%a0")], "", "None", [])
    drop_jump(ignored, "done")
    if counted:
        failed = drop_block(fn, "failed")
        landing = frame_inst("landing", [Operand("%addr", "%wasm.caught")], "", "exc")
        landing.targets = ["report"]
        failed.code.append(landing)
        report = drop_block(fn, "report")
        report.code.append(frame_inst("mach.load", [Operand("%ptr", "%wasm.caught")], "%wasm.raised", "exc"))
        drop_runtime(report, "recursion.restore", [base], "", "None", [])
        error = drop_runtime(report, "exc.begin", [Operand("exc", "%wasm.raised"), mark], "%wasm.error", "exc", [])
        name_word = drop_word(report, "%wasm.ename", GENNAME)
        report.code.append(frame_inst("mach.load", [name_word], "%wasm.equalname", "str"))
        drop_runtime(report, "gen.unraisable", [error, Operand("str", "%wasm.equalname"), Operand("%ptr", "%a0")],
                     "", "None", [])
        drop_runtime(report, "exc.restore", [handled], "", "None", [])
        drop_jump(report, "done")
    done = drop_block(fn, "done")
    done.code.append(frame_inst("mach.store", [state, Operand("int", str(GENDONE))]))
    # (then released: resumed at position 0, split_generator's wasm.release)
    done.code.append(frame_inst("mach.store", [drop_word(done, "%wasm.released", promise_words(m)), Operand("int", "0")]))
    done.code.append(frame_inst("gen.resume", [Operand(handle, "%a0")]))
    done.code.append(frame_inst("ret", []))
    return fn

# ---------- emission ----------

class Emitter:
    def __init__(self, m: Module, standard_exceptions: bool = False, guest_roots: bool = False, release_blocks: bool = False):
        self.m = m
        # release_blocks: empty each function's blocks once emitted (tools/wasm_from_source.py without a
        # fallback, whose module nothing reads afterwards; tests read them)
        self.release_blocks = release_blocks
        # PYSTACHY_TIMING=1: program.wasm.* stage records (docs/internals.md), which the caller reports
        self.times = PhaseTimes()
        self.funcs: list[Func] = []
        self.generator_targets: dict[str, str] = {}
        self.generator_handles: set[str] = set()
        self.standard_exceptions = standard_exceptions
        self.guest_roots = guest_roots
        self.rooted: set[str] = set()   # the functions whose calls may collect and then return (rooted_functions)
        self.collecting: set[str] = set()   # the functions whose calls may collect at all
        self.refs: set[int] = set()     # this function's locals that may hold a reference
        self.spills = False             # whether this function's calls keep values in frames (spill_sets)
        self.spill_local = -1           # the address of the call frame that keeps them
        self.late: list[str] = []       # kept values whose locals a call's frame needed before their definition
        self.rtdata_globals: dict[str, int] = {}   # @SYMBOL: the global index of its imported address
        self.rtdata_refs: list[tuple[int, str]] = []   # constants' words that hold a runtime data address
        self.dynamic_rows = 0                     # the data offset of the dynamic dispatch rows
        self.types = Types()
        self.imports: dict[str, Import] = {}
        self.import_order: list[str] = []
        self.fnindex: dict[str, int] = {}
        self.data = bytearray()
        self.addr: dict[str, int] = {}
        self.relocs: list[int] = []
        self.root_table = 0
        self.callbacks: dict[str, list[int]] = {}
        self.indirect_calls = False
        self.object_rows = 0
        self.recursion = False
        self.stack_frames = False
        self.catches = False
        self.exception_local = -1
        self.handler_stack = -1
        self.frame_local = -1
        self.dispatch_local = -1
        # structured control flow (Emitter.structure): each block's reverse postorder position,
        # whether it is a loop header or a merge node, its dominator tree children, and the
        # enclosing constructs a branch can name (kind 0: opaque, 1: a loop, 2: a block before a node)
        self.structured = False
        self.tree_pos: list[int] = []
        self.tree_header: list[bool] = []
        self.tree_merge: list[bool] = []
        self.tree_children: list[list[int]] = []
        self.ctx_kind: list[int] = []
        self.ctx_node: list[int] = []
        # per function
        self.fn = Func("")
        self.line = 0                   # the line of the instruction being emitted
        self.site_at: list[int] = []    # its calls' offsets in self.code, at self.site_line's lines
        self.site_line: list[int] = []
        self.sites: list[list[int]] = []  # each body's calls: offset in the body, line, ...
        self.locals: dict[str, int] = {}
        self.hi_locals: dict[str, int] = {}   # x: the local of x + HI (local() keeps it with locals)
        self.ltypes: list[int] = []
        self.compact_locals = False
        # each local index's offset and local, two ints a site: the first nsites ints are this
        # function's (one list for all functions, which keeps the longest's length)
        self.local_sites: list[int] = []
        self.nsites = 0
        self.kept: list[int] = []
        self.layouts: dict[str, list[str]] = {}   # each class's members (members)
        self.remap: list[int] = []
        self.nparams = 0
        self.code = bytearray()
        self.bindex: dict[str, int] = {}
        self.cur = 0
        self.phis: dict[str, list[Inst]] = {}
        self.depth_local = -1

    # -- module data: constants, then globals, each 8-aligned --
    # -- module data: constants, then globals, each 8-aligned. An address in it is relative to
    # the block until the loader adds the block's base at each of relocs (pystachy.reloc) --
    def lay_out_data(self) -> None:
        at = 0
        for c in self.m.consts:
            at = (at + 7) // 8 * 8
            self.addr[c.name] = at
            at += const_size(c)
        functions: dict[str, Func] = {}
        strings: set[str] = set()
        for c in self.m.consts:
            self.align8()
            if len(self.data) != self.addr[c.name]:
                raise Refused(f"layout of constant {c.name}")
            if c.kind == "string":
                codes = [ord(ch) for ch in c.text]
                ascii_only = True
                for x in codes:
                    if x > 255:
                        raise Refused(f"string constant {c.name} holds a character past a byte")
                    if x >= 128:
                        ascii_only = False
                self.word(len(codes))
                self.word(0)
                self.word(len(codes) + 1 if ascii_only else 0)
                for x in codes:
                    self.data.append(x)
                self.data.append(0)
            elif c.kind == "tuple" or c.kind == "listdata":
                # (lower_data: an i64 slot an item, lower_module.const_slot's; the empty tuple one slot)
                for item in c.items:
                    self.slot(item)
                if c.kind == "tuple" and len(c.items) == 0:
                    self.word(0)
            elif c.kind == "fieldnames":
                for r in c.refs:
                    self.ref(r)
            elif c.kind == "itab":
                # An interface's table for one implementation type (interfaces.py): its operations'
                # adapters as table indices, which calls through the interface call_indirect, and
                # null for one that nothing calls (lower_module's one null entry where it has none)
                if not functions:
                    functions = {fn.name: fn for fn in self.m.funcs}
                    strings = {data.name for data in self.m.consts if data.kind == "string"}
                if not c.refs:
                    self.ref("null")
                for r in c.refs:
                    if r == "null":
                        self.ref("null")
                    elif r in functions:
                        self.callback_ref(r)
                    else:
                        raise Refused(f"interface table {c.name}'s entry {r}")
            elif c.kind in ("exception", "callable"):
                if not functions:
                    functions = {fn.name: fn for fn in self.m.funcs}
                    strings = {data.name for data in self.m.consts if data.kind == "string"}
                if c.kind == "exception":
                    self.exception_descriptor(c, functions, strings)
                else:
                    self.callable_constant(c, functions)
            elif c.kind == "classrec" and len(c.refs) == RECORD_REFS["ReflRec"] and len(c.items) == RECORD_WORDS["ReflRec"]:
                # runtime.c's ReflRec at wasm32's offsets: its pointers from refs, its words from items
                nref = 0
                nword = 0
                for f in RTRECORDS["ReflRec"].split():
                    if f.endswith("*"):
                        self.ref(c.refs[nref])
                        nref += 1
                    else:
                        self.align8()
                        self.slot(c.items[nword])
                        nword += 1
                self.align8()
            elif c.kind == "classnames" and len(c.items) == len(c.refs):
                # runtime.c's ReflName for each name, at wasm32's offsets (RTRECORDS)
                for j in range(len(c.refs)):
                    start = len(self.data)
                    for f in RTRECORDS["ReflName"].split():
                        self.pad_to(start, rt_record_offset("ReflName", f, PTR))
                        if f == "name*":
                            self.ref(c.refs[j])
                        elif f == "kind":
                            self.slot(c.items[j])
                        else:
                            raise Refused(f"ReflName field {f}")
                    self.pad_to(start, rt_record_offset("ReflName", "", PTR))
            elif c.kind == "classfields" and len(c.items) == len(c.refs) and c.text.startswith("%C."):
                # runtime.c's ReflField for each field, at wasm32's offsets (RTRECORDS): its name and
                # descriptor, its byte offset in wasm32's layout of the class, and its "is assigned"
                # flag's (-1: always assigned)
                cls = c.text[3:]
                for j in range(0, len(c.refs) - 1, 2):
                    start = len(self.data)
                    for f in RTRECORDS["ReflField"].split():
                        self.pad_to(start, rt_record_offset("ReflField", f, PTR))
                        if f == "name*":
                            self.ref(c.refs[j])
                        elif f == "desc*":
                            self.ref(c.refs[j + 1])
                        elif f == "off":
                            self.word(self.field_offset(cls, int(c.items[j].v)))
                        elif f == "flag":
                            flag = c.items[j + 1].v
                            self.word(-1 if flag == "-1" else self.field_offset(cls, int(flag)))
                        else:
                            raise Refused(f"ReflField field {f}")
                    self.pad_to(start, rt_record_offset("ReflField", "", PTR))
            elif dyn_const_shape(c):
                if not functions:
                    functions = {fn.name: fn for fn in self.m.funcs}
                    strings = {data.name for data in self.m.consts if data.kind == "string"}
                self.dyn_record(c, functions)
            elif c.kind == "dynops" and len(c.refs) == len(RTRECORDS["DynOps"].split()) and len(c.items) == 0:
                # runtime.c's DynOps, which a class's DynType points to: its __iter__, __next__ and
                # __len__ callbacks, table indices as callbacks are (null where it lacks one)
                if not functions:
                    functions = {fn.name: fn for fn in self.m.funcs}
                    strings = {data.name for data in self.m.consts if data.kind == "string"}
                start = len(self.data)
                fields = RTRECORDS["DynOps"].split()
                for j in range(len(fields)):
                    self.pad_to(start, rt_record_offset("DynOps", fields[j], PTR))
                    self.function_ref(c.refs[j], ["dyn"], "int" if fields[j] == "len*" else "dyn", "DynOps callback", functions)
                self.pad_to(start, rt_record_offset("DynOps", "", PTR))
            elif c.kind == "dynrefl" and len(c.refs) == 2 and len(c.items) == 0:
                # runtime.c's DynRefl: a class's __qualname__ and __module__ strings
                self.ref(c.refs[0])
                self.ref(c.refs[1])
            elif c.kind == "mpz" and c.text.lstrip("-").isdigit():
                # mpz/mpz.c's magnitude: its signed limb count, then its base-2**30 limbs
                self.word(int(c.text))
                for limb in c.items:
                    self.data.extend(struct.pack("<I", int(limb.v)))
            else:
                raise Refused(f"constants of kind {c.kind}")
        for g in self.m.order:
            self.align8()
            self.addr[g] = len(self.data)
            t = self.m.globals[g]
            n = size_align(value_ll(t))[0]
            for _ in range(n):
                self.data.append(0)
        self.align8()
        if self.m.objects:
            self.object_rows = len(self.data)
            functions = {fn.name: fn for fn in self.m.funcs}
            if len(functions) != len(self.m.funcs):
                raise Refused("duplicate function in object dispatch module")
            for idx in range(len(self.m.objects)):
                cls = self.m.objects[idx]
                # wasm/reactor.c indexes these four wasm32 function pointers by class ID. A union's
                # helpers take its ID's name, as lower_module.gen_dispatch calls them
                symbol = cls if cls in self.m.classes else "union." + str(idx)
                for op in ("repr", "eq", "cmp", "hash"):
                    if (op in ("eq", "cmp") and cls not in self.m.compared) or (op == "hash" and cls not in self.m.hashed):
                        self.ref("null")
                        continue
                    target = "@o." + op + "." + symbol
                    params = ["int", cls, cls] if op == "cmp" else [cls] if op == "hash" else [cls, cls]
                    result = "str" if op == "repr" else "int" if op == "hash" else "bool"
                    if target not in functions or functions[target].ptypes != params or functions[target].ret != result:
                        raise Refused(f"object callback {target} must take {params} and return {result}")
                    self.callback_ref(target)
        if self.m.unequal or self.m.crossed:
            # wasm/reactor.c's DynamicDispatch by class ID: @o.ne.<class> and @o.x.<class>
            functions = {fn.name: fn for fn in self.m.funcs}
            self.dynamic_rows = len(self.data)
            for cls in self.m.objects:
                if cls in self.m.unequal:
                    self.function_ref("@o.ne." + cls, [cls, cls], "bool", "object callback", functions)
                else:
                    self.ref("null")
                if cls in self.m.crossed:
                    self.function_ref("@o.x." + cls, ["int", cls, "dyn"], "int", "object callback", functions)
                else:
                    self.ref("null")
        self.root_table = len(self.data)
        for g in self.m.roots:
            # (a promoting int's root is its hi word, which lowering names by a GEP of its global)
            hi = g[len(BIG_ROOT):-len(BIG_ROOT_END)] if g.startswith(BIG_ROOT) and g.endswith(BIG_ROOT_END) else ""
            if hi != "" and self.m.globals.get(hi, "") == BIG:
                self.relocs.append(len(self.data))
                self.data.extend(struct.pack("<I", self.addr[hi] + 8))
                continue
            if g not in self.m.globals or lt(self.m.globals[g]) != "ptr":
                raise Refused(f"global root requires a pointer slot: {g}")
            self.ref(g)

        for slot in self.generator_targets:
            self.align8()
            self.addr[slot] = len(self.data)
            self.callback_ref(self.generator_targets[slot])

    def exception_descriptor(self, c: Const, functions: dict[str, Func], strings: set[str]) -> None:
        # runtime.c's ExcClass: two string pointers, then three wasm32 function
        # pointers (table indices). SystemExit subclasses supply the last callback.
        cls = c.name[3:]
        if not c.name.startswith("@x.") or cls not in self.m.classes or len(c.refs) != RECORD_REFS["ExcClass"]:
            raise Refused(f"exception descriptor {c.name}")
        if c.refs[0] not in strings or c.refs[1] not in strings:
            raise Refused(f"exception descriptor {c.name} requires string names")
        self.ref(c.refs[0])
        self.ref(c.refs[1])
        for j in range(2, len(c.refs)):
            target = c.refs[j]
            if j == len(c.refs) - 1 and target == "null":
                self.ref("null")
                continue
            result = "exc" if j == len(c.refs) - 1 else "str"
            if target not in functions or functions[target].ptypes != [cls] or functions[target].ret != result:
                raise Refused(f"exception callback {target} must take {cls} and return {result}")
            self.callback_ref(target)

    def callable_constant(self, c: Const, functions: dict[str, Func]) -> None:
        if c.name.startswith("@x.mk."):
            # pys_exc_ctor walks (class descriptor, constructor) pairs up to NULL.
            if len(c.refs) < 2 or len(c.refs) % 2 or c.refs[-2:] != ["null", "null"]:
                raise Refused(f"invalid exception constructor table {c.name}")
            for j in range(0, len(c.refs) - 2, 2):
                cls = c.refs[j]
                ctor = c.refs[j + 1]
                if not cls.startswith("@x.") or cls[3:] not in self.m.classes or ctor not in functions or functions[ctor].ret != "exc":
                    raise Refused(f"invalid exception constructor {ctor} for {cls}")
                self.ref(cls)
                self.callback_ref(ctor)
            self.ref("null")
            self.ref("null")
        else:
            # A static Callable stores its adapter's code and a null environment.
            if len(c.refs) != 2 or c.refs[0] not in functions or c.refs[1] != "null":
                raise Refused(f"invalid callable constant {c.name}")
            self.callback_ref(c.refs[0])
            self.ref("null")

    def callback_ref(self, target: str) -> None:
        if target not in self.callbacks:
            self.callbacks[target] = []
        self.callbacks[target].append(len(self.data))
        self.data.extend(bytes(4))

    def ref(self, name: str) -> None:
        # a 4-byte address: null, a constant's (relocated), or the runtime's data (RTDATA), which
        # is in the reactor's memory: the start function stores it (rtdata_refs)
        if name == "null":
            self.data.extend(bytes(4))
        elif name in self.addr:
            self.relocs.append(len(self.data))
            self.data.extend(struct.pack("<I", self.addr[name]))
        elif name.startswith("@") and name[1:] in self.m.rtdatas:
            self.rtdata_refs.append((len(self.data), name))
            self.data.extend(bytes(4))
        else:
            raise Refused(f"a constant's reference to {name}")

    def function_ref(self, target: str, params: list[str], result: str, what: str, functions: dict[str, Func]) -> None:
        # a C function pointer that the runtime calls: the table index of a program function of
        # exactly that signature (call_indirect checks it)
        if target == "null":
            self.ref("null")
            return
        if target not in functions or functions[target].ptypes != params or functions[target].ret != result:
            raise Refused(f"{what} {target} must take {params} and return {result}")
        self.callback_ref(target)

    def dyn_record(self, c: Const, functions: dict[str, Func]) -> None:
        # runtime.c's DynType, Dyn or DynRoleType at wasm32's offsets (RTRECORDS), as
        # lower_module.lower_data lays out a dynamic constant
        start = len(self.data)
        if c.kind == "dyntype":
            # (refs past those given are null, as rt_record_values makes them)
            refs = c.refs[:6] + ["null" for _ in range(6 - min(6, len(c.refs)))]
            nref = 0
            nword = 0
            for f in RTRECORDS["DynType"].split():
                self.pad_to(start, rt_record_offset("DynType", f, PTR))
                if f.endswith("*"):
                    self.ref(refs[nref])
                    nref += 1
                else:
                    self.slot(c.items[nword])
                    nword += 1
            self.pad_to(start, rt_record_offset("DynType", "", PTR))
            if len(c.refs) == 7:
                self.ref(c.refs[6])  # (DynRoleType's role, after its DynType)
            return
        self.ref(c.refs[0])  # the box's DynType
        self.pad_to(start, rt_record_offset("Dyn", "v", PTR))
        if c.kind == "dynbox":
            self.ref(c.refs[-1])  # (its payload: that constant's address, zero-extended)
            self.data.extend(bytes(4))
        elif c.kind == "dynint":
            self.word(int(c.items[0].v))
        else:
            self.data.extend(float_bytes(c.items[0].v))

    def slot(self, v: Operand) -> None:
        # an 8-byte slot of a constant tuple's item: as lower_module.const_slot gives it
        if v.t == "int":
            self.word(int(v.v))
        elif v.t == "bool":
            self.word(1 if v.v == "true" else 0)
        elif v.v == "null":
            self.word(0)
        elif v.t == "float":
            self.data.extend(float_bytes(v.v))
        elif v.v.startswith("@"):
            self.ref(v.v)
            self.data.extend(bytes(4))
        else:
            raise Refused(f"a constant item {v.t} {v.v}")

    def align8(self) -> None:
        while len(self.data) % 8 != 0:
            self.data.append(0)

    def pad_to(self, start: int, at: int) -> None:
        # zeros up to offset at of the record that begins at start
        while len(self.data) < start + at:
            self.data.append(0)

    def word(self, v: int) -> None:
        self.data.extend(struct.pack("<q", v))

    # -- runtime functions, imported from runtime.wasm by symbol --
    def runtime(self, key: str) -> Import:
        if key not in RUNTIME:
            raise Refused(f"runtime entry {key}")
        sym = rtsym(key)
        sym = LIBC_WRAPPERS.get(sym, sym)
        if not sym.startswith("pys_"):
            raise Refused(f"runtime symbol {sym}")
        if sym not in self.imports:
            ll = [rtll(t) for t in rtsig(key)]
            params = [wasm_type(t) for t in ll[1:]]
            results: list[int] = [] if ll[0] == "void" else [wasm_type(ll[0])] if ll[0] != BIG_LL else []
            if ll[0] == BIG_LL:
                params = [I32] + params
            self.imports[sym] = Import(sym, ll, self.types.of(params, results))
            self.import_order.append(sym)
        return self.imports[sym]

    def import_table_setter(self, sym: str) -> None:
        self.imports[sym] = Import(sym, ["void", "ptr", "i32"], self.types.of([I32, I32], []))
        self.import_order.append(sym)

    def rooted_functions(self) -> set[str]:
        # The functions whose activations a collection can find running below them and still need:
        # those whose calls may collect and then return, and those with a handler whose calls may
        # collect on their way to it. A runtime call counts as collecting and returning unless
        # RETURNS_UNCOLLECTED names it; one that collects only as it raises (a recursion limit's
        # RecursionError, raise) does not return.
        ret: dict[str, bool] = {}
        any_: dict[str, bool] = {}
        caught: dict[str, bool] = {}
        callees: dict[str, list[str]] = {}
        for fn in self.funcs:
            r = fn.coroutine or (fn.name == "@main.init" and "@g.atexit$_hook" in self.m.globals)
            a = r or fn.frame_bytes > 0
            c = False
            out: list[str] = []
            for b in fn.blocks:
                for i in b.code:
                    if i.is_invoke():
                        c = True
                    if i.op == "rt":
                        key = i.fields.get("entry", "")
                        if key in INLINE_RECURSION:
                            a = a or key == "recursion.enter"
                        elif key not in INLINE_RT:
                            a = True
                            r = r or self.rt_key(i) not in RETURNS_UNCOLLECTED
                    elif i.op in ("icall", "gen.resume", "alloc.fixed", "vtuple.make"):
                        r = True
                    elif i.op == "exc.match":
                        a = True
                    elif i.op in ("raise", "throw"):
                        a = True
                    elif i.op == "call":
                        out.append(i.fields.get("callee", ""))
                    elif i.op == "init":
                        out.append("@init." + i.fields.get("module", ""))
            ret[fn.name] = r or (c and a)   # (a handler that takes a collection's exception may return)
            any_[fn.name] = a or r
            caught[fn.name] = c
            callees[fn.name] = out
        changed = True
        while changed:
            changed = False
            for name in callees:
                for callee in callees[name]:
                    if callee not in ret:
                        if not ret[name]:   # (refused at the call; meanwhile, unknown)
                            ret[name] = any_[name] = changed = True
                    else:
                        if ret[callee] and not ret[name]:
                            ret[name] = changed = True
                        if any_[callee] and not any_[name]:
                            any_[name] = changed = True
                if caught[name] and any_[name] and not ret[name]:
                    ret[name] = changed = True
        out_set: set[str] = set()
        for name in ret:
            if ret[name]:
                out_set.add(name)
            if any_[name]:
                self.collecting.add(name)
        return out_set

    def collect_imports(self) -> None:
        # every runtime function the functions call, before function indexes are assigned
        if "@g.atexit$_hook" in self.m.globals:
            self.runtime("exit_hook")
        if self.m.objects:
            self.import_table_setter("pys_wasi_set_object_dispatch")
        if self.m.unequal or self.m.crossed:
            self.import_table_setter("pys_wasi_set_dynamic_dispatch")
        if self.m.roots:
            self.import_table_setter("pys_wasi_set_global_roots")
        if self.guest_roots:
            self.imports["pys_wasi_set_guest_roots"] = Import("pys_wasi_set_guest_roots", ["void"], self.types.of([], []))
            self.import_order.append("pys_wasi_set_guest_roots")
        for fn in self.funcs:
            if fn.frame_bytes or (self.guest_roots and fn.name in self.collecting):
                self.stack_frames = True
                self.runtime("recursion.stack")
            for b in fn.blocks:
                for i in b.code:
                    if i.is_invoke():
                        self.catches = True
                    if i.op == "rt" and i.fields.get("entry", "") in INLINE_RECURSION:
                        self.recursion = True
                        if i.fields["entry"] == "recursion.enter":
                            self.runtime("recursion.error")
                    elif i.op == "rt" and i.fields.get("entry", "") not in INLINE_RT:
                        self.runtime(self.rt_key(i))
                    elif i.op == "alloc.fixed" or i.op == "vtuple.make":
                        self.alloc_import()
                    elif i.op == "raise":
                        self.runtime("raise")
                    elif i.op == "throw":
                        self.runtime("throw")
                    elif i.op == "exc.match":
                        self.runtime("exc.in")
        if self.recursion:
            self.runtime("recursion.error")

    def alloc_import(self) -> Import:
        return self.runtime(RTSYM["pys_new" if "allocelide" in items_of(self.m.attrs.get("opts", "[]")) else "pys_alloc"])

    def rt_key(self, i: Inst) -> str:
        key = i.fields.get("entry", "")
        hole = int(i.fields.get("hole", "0"))
        if hole > 0 and key == "list.new" and atomic_list(self.m.holes.get(hole, "")):
            return RTSYM["pys_list_new_atomic"]
        if hole > 0 and key == "dict.new" and atomic_dict(self.m.holes.get(hole, "")):
            return RTSYM["pys_dict_new_atomic"]
        return key

    # -- functions --
    def local(self, name: str, wt: int, ref: bool = True) -> int:
        # ref: the value may be a reference, which guest roots keep where the collector's scan reads
        if name not in self.locals:
            self.locals[name] = len(self.ltypes)
            if name.endswith(HI):
                self.hi_locals[name[:len(name) - len(HI)]] = len(self.ltypes)
            self.ltypes.append(wt)
            if wt != F64 and ref:
                self.refs.add(self.locals[name])
        return self.locals[name]

    def scratch(self, wt: int) -> int:
        self.ltypes.append(wt)
        return len(self.ltypes) - 1

    def op(self, b: int) -> None:
        self.code.append(b)

    def call_op(self, b: int) -> None:
        # a call (b) whose offset a traceback's frame may name: noted with the current line
        if self.line > 0:
            self.site_at.append(len(self.code))
            self.site_line.append(self.line)
        self.code.append(b)

    def local_op(self, opcode: int, k: int) -> None:
        self.code.append(opcode)
        if self.remap:
            uleb(self.code, self.remap[k])
        else:
            if self.compact_locals:
                if self.nsites < len(self.local_sites):
                    self.local_sites[self.nsites] = len(self.code)
                    self.local_sites[self.nsites + 1] = k
                else:
                    self.local_sites.append(len(self.code))
                    self.local_sites.append(k)
                self.nsites += 2
            uleb(self.code, k)

    def get(self, k: int) -> None:
        self.local_op(0x20, k)

    def set(self, k: int) -> None:
        self.local_op(0x21, k)

    def spill(self, i: Inst) -> int:
        # Below the stack pointer, a frame that keeps the values a call may need once it has
        # collected, where the collector's stack scan reads them; its size, released after the call
        # (an exception's handler restores the stack pointer). i64 locals can hold packed
        # references: the conservative wasm32 scan finds their low word, as an i32 local's pointer.
        if not i.keep:
            return 0
        ks = self.kept   # (its first nkept: a list kept for the emitter, as clear() frees storage)
        nkept = 0
        for name in i.keep:
            if name not in self.locals:
                self.late.append(name)   # (defined further on: function emits fn again)
                continue
            nkept = self.keep_local(self.locals[name], nkept)
            nkept = self.keep_local(self.hi_locals.get(name, -1), nkept)
        if nkept == 0:
            return 0
        size = (8 * nkept + 15) // 16 * 16
        self.op(0x23)  # global.get rt.__stack_pointer
        uleb(self.code, 2)
        self.i32c(size)
        self.op(0x6B)  # i32.sub
        self.local_op(0x22, self.spill_local)
        self.op(0x24)  # global.set rt.__stack_pointer
        uleb(self.code, 2)
        for j in range(nkept):
            self.get(self.spill_local)
            self.get(ks[j])
            if self.ltypes[ks[j]] == I32:
                self.op(0xAD)  # i64.extend_i32_u: the whole slot, no stale upper word
            self.mem(0x37, 3, 8 * j)
        if 8 * nkept < size:
            self.get(self.spill_local)
            self.i64c(0)
            self.mem(0x37, 3, 8 * nkept)
        return size

    def keep_local(self, k: int, count: int) -> int:
        # the first count of kept, then local k if it may hold a reference and is not among them:
        # their count
        if k not in self.refs:
            return count
        for j in range(count):
            if self.kept[j] == k:
                return count
        return put(self.kept, count, k)

    def release(self, size: int) -> None:
        # (cleared first: a later scan of the dead stack below a live frame must not find its values)
        for offset in range(0, size, 8):
            self.get(self.spill_local)
            self.i64c(0)
            self.mem(0x37, 3, offset)
        if size:
            self.get(self.spill_local)
            self.i32c(size)
            self.op(0x6A)
            self.op(0x24)  # global.set rt.__stack_pointer
            uleb(self.code, 2)

    def spill_sets(self, fn: Func) -> bool:
        # Sets Inst.keep for each call in fn that may collect and then return, or that may collect
        # on its way to a handler here: the parameters, slots and values live after it, and the
        # operands vtuple.make stores after its allocation (other calls' callees keep their own).
        # A call that cannot collect needs no frame. Whether any call has one.
        out = False
        for blk in fn.blocks:
            for i in blk.code:
                if i.keep:
                    i.keep = []
        if not self.guest_roots or fn.name not in self.collecting:
            return out
        values: dict[str, int] = {}
        for j in range(len(fn.ptypes)):
            values[f"%a{j}"] = j
        for slot in fn.slots:
            values[slot] = len(values)
        for blk in fn.blocks:
            for i in blk.code:
                for name in i.res:
                    if name not in values:
                        values[name] = len(values)
        names = [name for name in values]
        n = len(values)
        count = len(fn.blocks)
        uses: list[list[int]] = [[] for _ in range(count)]
        defs: list[list[int]] = [[] for _ in range(count)]
        edge_uses: list[list[int]] = [[] for _ in range(count)]
        successors: list[list[int]] = [[] for _ in range(count)]
        written_in = [-1] * n   # the block whose code so far writes each value
        read_in = [-1] * n      # the block whose uses list it
        for bi in range(count):
            self.times.safepoint(COLLECTING)
            for i in fn.blocks[bi].code:
                if i.op == "phi":
                    for j in range(len(i.args)):   # (read at the end of the edge's source)
                        if i.args[j].v in values:
                            edge_uses[self.bindex[i.targets[j]]].append(values[i.args[j].v])
                else:
                    for j in range(len(i.args)):
                        if self.reads_operand(i, j, values):
                            v = values[i.args[j].v]
                            if written_in[v] != bi and read_in[v] != bi:
                                read_in[v] = bi
                                uses[bi].append(v)
                    for label in i.targets:
                        successors[bi].append(self.bindex[label])
                    if i.op == "check":
                        successors[bi].append(self.bindex[fn.cold[i.fields.get("key", "") or i.fields.get("message", "")]])
                for name in i.res:
                    if name in values and written_in[values[name]] != bi:
                        written_in[values[name]] = bi
                        defs[bi].append(values[name])
                if self.writes_slot(i):
                    v = values[i.args[0].v]
                    if written_in[v] != bi:
                        written_in[v] = bi
                        defs[bi].append(v)
        live_out = live_after(uses, defs, edge_uses, successors, n)
        # A pointer into an object that another kept value or a reference parameter (which no code
        # writes) also points into needs no root of its own: the collector moves nothing and finds an
        # object from any pointer into it (runtime.c's page map). A word's address, a generator's
        # promise and a cast of a reference point into their operand's object.
        bases: dict[str, str] = {}
        for blk in fn.blocks:
            for i in blk.code:
                if (len(i.res) == 1 and i.args and i.args[0].v in values and i.args[0].v not in fn.slots
                        and (i.op in ("mach.addr", "gen.promise") or (i.op == "cast" and reference_type(i.args[0].t)
                                                                      and reference_type(i.t)))):
                    bases[i.res[0]] = i.args[0].v
        base = [-1] * n   # (bases, by number)
        for name in bases:
            base[values[name]] = values[bases[name]]
        param = [False] * n   # (the reference parameters)
        for j in range(len(fn.ptypes)):
            if reference_type(fn.ptypes[j]):
                param[j] = True
        # (the values live at each point of a block, scanned backwards from its end, which a call
        # keeps in the order of their numbers; written[v] == k: the kth instruction scanned writes v;
        # kept[v] == k: it keeps v)
        live = BitSet(n)
        written = [-1] * n
        kept = [-1] * n
        scanned = 0
        outs: list[int] = []   # (a block's live_out, kept for the call)
        for bi in range(count):
            self.times.safepoint(COLLECTING)
            live.clear()
            nouts = live_out.fill(bi, outs)
            for x in range(nouts):
                live.add(outs[x])
            code = fn.blocks[bi].code
            for j in range(len(code) - 1, -1, -1):
                i = code[j]
                if i.op == "phi":
                    continue
                scanned += 1
                for name in i.res:
                    if name in values:
                        written[values[name]] = scanned
                if self.writes_slot(i):
                    written[values[i.args[0].v]] = scanned
                if self.collects(i):
                    i.keep = []
                    v = live.next_member(0)
                    while v >= 0:
                        if written[v] != scanned:
                            k = v
                            at = base[v]
                            while at >= 0:
                                if param[at] or (live.has(at) and written[at] != scanned):
                                    k = at
                                at = base[at]
                            if kept[k] != scanned:
                                kept[k] = scanned
                                i.keep.append(names[k])
                        v = live.next_member(v + 1)
                    if i.op == "vtuple.make":
                        i.keep += [a.v for a in i.args if a.v in values]
                    out = True
                for name in i.res:
                    if name in values:
                        live.discard(values[name])
                if self.writes_slot(i):
                    live.discard(values[i.args[0].v])
                for j in range(len(i.args)):
                    if self.reads_operand(i, j, values):
                        live.add(values[i.args[j].v])
        return out

    def reads_operand(self, i: Inst, j: int, values: dict[str, int]) -> bool:
        # whether i reads its operand j, a parameter, slot or value (store and landing write their
        # first operand's slot)
        v = i.args[j].v
        return v in values and not (j == 0 and v in self.fn.slots and (i.op == "store" or i.op == "landing"))

    def writes_slot(self, i: Inst) -> bool:
        # whether i writes the slot of its first operand, besides its results
        return (i.op == "store" or i.op == "landing") and len(i.args) > 0 and i.args[0].v in self.fn.slots

    def collects(self, i: Inst) -> bool:
        # whether a collection during i's call may need this function's values: it may collect and
        # return, or i has a handler here and may collect at all (rooted_functions' rules)
        invoke = i.is_invoke()
        if i.op == "rt":
            key = i.fields.get("entry", "")
            if key in INLINE_RECURSION or key in INLINE_RT:
                return False
            return invoke or self.rt_key(i) not in RETURNS_UNCOLLECTED
        if i.op in ("call", "init"):
            callee = i.fields.get("callee", "") if i.op == "call" else "@init." + i.fields.get("module", "")
            return callee not in self.fnindex or callee in self.rooted or (invoke and callee in self.collecting)
        return i.op in ("icall", "gen.resume", "alloc.fixed", "vtuple.make")

    def i32c(self, v: int) -> None:
        self.code.append(0x41)
        # LLVM may spell a 32-bit mask as an unsigned decimal. Wasm i32.const
        # expects a signed immediate with the same 32-bit pattern.
        sleb(self.code, v - 4294967296 if 2147483648 <= v <= 4294967295 else v)

    def i64c(self, v: int) -> None:
        self.code.append(0x42)
        sleb(self.code, v)

    def mem(self, opcode: int, align: int, offset: int) -> None:
        self.code.append(opcode)
        uleb(self.code, align)
        uleb(self.code, offset)

    def data_addr(self, sym: str, offset: int) -> None:
        # the address of module data sym: env.data's base plus its offset
        self.code.append(0x23)
        uleb(self.code, 0)
        self.i32c(self.addr[sym] + offset)
        self.op(0x6A)

    def push(self, a: Operand, ll: str) -> None:
        # push operand a as LLVM type ll
        if ll == BIG_LL:
            self.push_half(a, 0)
            self.push_half(a, 1)
            return
        v = a.v
        wt = wasm_type(ll)
        if v in self.fn.tuple_offsets:
            if ll != "ptr":
                raise Refused(f"tuple frame address {v} as {ll}")
            self.get(self.frame_local)
            offset = self.fn.tuple_offsets[v]
            if offset:
                self.i32c(offset)
                self.op(0x6A)
        elif v.startswith("%"):
            if v in self.fn.slots:
                raise Refused(f"the address of slot {v} as a value")
            if v not in self.locals:
                raise Refused(f"value {v} used before it is defined")
            k = self.locals[v]
            have = self.ltypes[k]
            self.get(k)
            if have != wt:
                if have == I32 and wt == I64:
                    self.op(0xAD)  # (i64.extend_i32_u: a bool to an i64 parameter)
                else:
                    raise Refused(f"{v} of type {a.t} as {ll}")
        elif v.startswith("@"):
            if v in self.addr and wt == I32:
                self.data_addr(v, 0)
            elif v in self.rtdata_globals and wt == I32:
                self.code.append(0x23)  # global.get rt.SYMBOL: the runtime's data address
                uleb(self.code, self.rtdata_globals[v])
            elif v in self.fnindex and ll == "ptr":
                # Bound and captured callables store code in heap objects. Read its
                # relocated table index from a slot populated by the start function.
                if v not in self.callbacks:
                    self.callback_ref(v)
                self.code.extend(b"\x23\x00")  # global.get env.data
                self.mem(0x28, 2, self.callbacks[v][0])
            else:
                raise Refused(f"symbol {v} as a value")
        elif v == "true" or v == "false":
            if wt == I64:
                self.i64c(1 if v == "true" else 0)
            else:
                self.i32c(1 if v == "true" else 0)
        elif v == "null" or v == "zeroinitializer":
            if wt != I32:
                raise Refused(f"null as {ll}")
            self.i32c(0)
        elif v.startswith("ptrtoint (ptr ") and v.endswith(" to i64)") and wt == I64:
            # A dict/set key descriptor. A populated dict can retain the KTAG bit
            # (2) in its aligned descriptor address as gen_key_kind specifies.
            sym = v[len("ptrtoint (ptr "):len(v) - len(" to i64)")]
            tag = 0
            if sym.startswith("getelementptr (i8, ptr @") and sym.endswith(", i64 2)"):
                sym = sym[len("getelementptr (i8, ptr "):len(sym) - len(", i64 2)")]
                tag = 2
            if sym in self.rtdata_globals and tag == 0:
                self.code.append(0x23)  # global.get rt.SYMBOL (the runtime's data, as a word)
                uleb(self.code, self.rtdata_globals[sym])
            elif sym in self.addr:
                self.data_addr(sym, tag)
            else:
                raise Refused(f"symbol {sym} as a value")
            self.op(0xAD)
        elif wt == F64:
            self.op(0x44)
            self.code.extend(float_bytes(v))
        elif not is_number(v) or "." in v or "e" in v:
            raise Refused(f"an operand {v} as {ll}")
        elif wt == I64:
            self.i64c(int(v))
        else:
            self.i32c(int(v))

    def define(self, name: str, t: str) -> int:
        if t == BIG:
            self.local(name + HI, I32, True)
            return self.local(name, I64, False)
        return self.local(name, wasm_type(value_ll(t)), t not in SCALARS)

    def function(self, fn: Func) -> list[bytearray]:
        # Blocks follow the IR's order, which need not put a definition before every call its value
        # is live across: a second pass declares those values' locals first (spill)
        out = self.emit_function(fn, [])
        if self.late:
            late = [(x, self.ltypes[self.locals[x]], self.locals[x] in self.refs)
                    for name in self.late for x in (name, name + HI) if x in self.locals]
            self.sites.pop()
            again = self.times.start()
            out = self.emit_function(fn, late)
            self.times.end("program.wasm.reemit", again)
            if self.late:
                raise Refused(f"guest root {self.late[0]} without a definition in {fn.name}")
        return out

    def emit_function(self, fn: Func, late: list[tuple[str, int, bool]]) -> list[bytearray]:
        # its body, in parts: its size, locals and prologue, its blocks, its tail
        started = self.times.start()
        self.fn = fn
        self.refs = set()
        self.late = []
        self.locals = {}
        self.hi_locals = {}
        self.remap = []
        self.nsites = 0
        self.compact_locals = False
        self.ltypes = []
        self.code = bytearray()
        self.site_at = []
        self.site_line = []
        self.line = 0
        self.depth_local = -1
        # (a parameter of type None is not passed, as lowering's IFn.ps: its uses read a null local)
        for j in range(len(fn.ptypes)):
            if fn.ptypes[j] == BIG:
                self.local(f"%a{j}", I64, False)
                self.local(f"%a{j}{HI}", I32, True)
            elif fn.ptypes[j] != "None":
                self.local(f"%a{j}", wasm_type(value_ll(fn.ptypes[j])), fn.ptypes[j] not in SCALARS)
        self.nparams = len(self.ltypes)
        for j in range(len(fn.ptypes)):
            if fn.ptypes[j] == "None":
                self.local(f"%a{j}", I32)
        for s in fn.slots:
            self.define(s, fn.slots[s])
        for name, wt, ref in late:
            self.local(name, wt, ref)
        self.frame_local = self.scratch(I32) if fn.frame_bytes else -1
        self.exception_local = -1
        self.handler_stack = -1
        self.bindex = fn.block_indices()
        self.times.end("program.wasm.code", started)
        started = self.times.start()
        self.spills = self.spill_sets(fn)
        self.times.end("program.wasm.liveness", started)
        self.times.safepoint(COLLECTING)  # (a long function's liveness sets are tens of MiB: they go before its code is made)
        started = self.times.start()
        self.spill_local = self.scratch(I32) if self.spills else -1
        self.phis = {}
        # Finalization marks functions whose activations can recur with recursion.enter.
        # Compact only those frames, so ordinary one-shot calls keep the short lowering path.
        # SSA values share locals where their lifetimes do not meet (register_colors): fewer locals for
        # V8's baseline compiler, which runs a long call's loops, and smaller frames for recursion
        if fn.blocks:
            self.compact_locals = True
        for b in fn.blocks:
            for i in b.code:
                if i.op != "phi" and i.targets and i is not b.code[-1]:
                    self.compact_locals = False  # only terminal edges are modeled in textual IR
                if self.exception_local < 0 and i.is_invoke():
                    self.exception_local = self.scratch(I32)
                    self.handler_stack = self.frame_local if self.frame_local >= 0 else self.scratch(I32)
                elif i.op == "phi":
                    self.define(i.res[0], i.t)
                    if b.label not in self.phis:
                        self.phis[b.label] = []
                    self.phis[b.label].append(i)
        n = len(fn.blocks)
        self.dispatch_local = -1
        self.times.end("program.wasm.code", started)
        started = self.times.start()
        self.structured = self.structure(fn)
        self.times.end("program.wasm.structure", started)
        self.times.safepoint(COLLECTING)
        started = self.times.start()
        if self.structured:
            self.ctx_kind = []
            self.ctx_node = []
            self.do_tree(0)
        else:
            # Forward edges branch out of nested blocks. Only a backedge needs a
            # dispatcher: emit the body first so goto can request one on demand.
            for j in range(n):
                if j > 0:
                    self.op(0x0B)
                self.emit_block(j)
        packed = self.ltypes
        blocks = self.code
        calls = self.site_at
        self.times.end("program.wasm.code", started)
        self.times.safepoint(COLLECTING)
        started = self.times.start()
        if self.compact_locals:
            self.times.end("program.wasm.code", started)
            started = self.times.start()
            self.remap, packed = register_colors(fn, self.bindex, self.locals, self.ltypes)
            self.times.end("program.wasm.colors", started)
            self.times.safepoint(COLLECTING)
            started = self.times.start()
            blocks = remap_locals(self.code, self.local_sites, self.nsites, self.remap, calls)
        lines = self.site_line
        self.site_at = []
        self.site_line = []
        self.line = fn.line  # the prologue's calls: a recursion limit's
        self.code = bytearray()
        if fn.name == "@main.init" and "@g.atexit$_hook" in self.m.globals:
            self.call_import(self.runtime("exit_hook"), [Operand("%ptr", "@g.atexit$_hook")])
        if self.frame_local >= 0:
            self.enter_frame()
        if self.handler_stack >= 0 and self.frame_local < 0:
            self.op(0x23)  # global.get rt.__stack_pointer at function entry
            uleb(self.code, 2)
            self.set(self.handler_stack)
        if self.dispatch_local >= 0:
            self.op(0x03)
            self.op(VOID)
        for j in range(1, n if not self.structured else 1):
            self.op(0x02)
            self.op(VOID)
        if self.dispatch_local >= 0:
            self.op(0x02)
            self.op(VOID)
            self.get(self.dispatch_local)
            self.op(0x0E)
            uleb(self.code, n)
            for j in range(n):
                uleb(self.code, j)
            uleb(self.code, 0)
            self.op(0x0B)
        prologue = len(self.code)
        tail = bytearray()
        if self.dispatch_local >= 0:
            tail.append(0x0B)
        tail.append(0x00)
        tail.append(0x0B)
        # One local declaration per consecutive run of the same Wasm type.
        decls = bytearray()
        groups = 0
        j = self.nparams
        while j < len(packed):
            wt = packed[j]
            end = j + 1
            while end < len(packed) and packed[end] == wt:
                end += 1
            uleb(decls, end - j)
            decls.append(wt)
            groups += 1
            j = end
        counts = bytearray()
        uleb(counts, groups)
        # (the body's size, its locals, then its code: the prologue, then the blocks and tail, which
        # the code section copies)
        out = bytearray()
        uleb(out, len(counts) + len(decls) + prologue + len(blocks) + len(tail))
        out.extend(counts)
        out.extend(decls)
        head = len(out)
        out.extend(self.code)
        # each call's offset in out, and its line: the prologue's, then the blocks'
        sites: list[int] = []
        if fn.pyname != "":
            for k in range(len(self.site_at)):
                sites.append(head + self.site_at[k])
                sites.append(self.site_line[k])
            for k in range(len(calls)):
                sites.append(head + prologue + calls[k])
                sites.append(lines[k])
        self.sites.append(sites)
        self.site_at = []
        self.site_line = []
        self.remap = []
        self.compact_locals = False
        self.times.end("program.wasm.code", started)
        return [out, blocks, tail]

    def enter_frame(self) -> None:
        # Reserve an ABI-aligned frame on the reactor's linear-memory stack. Its
        # pys_on_stack check must recognize *args tuples before a callee keeps them.
        size = (self.fn.frame_bytes + 15) // 16 * 16
        self.op(0x23)  # global.get rt.__stack_pointer (global 2)
        uleb(self.code, 2)
        self.op(0xAD)  # i64.extend_i32_u, so subtracting a large frame cannot wrap
        self.op(0x23)  # global.get rt.pys_recursion_state
        uleb(self.code, 1)
        self.mem(0x29, 3, 16)  # native stack floor, including runtime call margin
        self.i64c(size)
        self.op(0x7C)
        self.op(0x54)  # i64.lt_u
        self.op(0x04)
        self.op(VOID)
        self.call_import(self.runtime("recursion.stack"), [])
        self.op(0x00)
        self.op(0x0B)
        self.op(0x23)
        uleb(self.code, 2)
        self.i32c(size)
        self.op(0x6B)  # i32.sub
        self.local_op(0x22, self.frame_local)  # local.tee frame
        self.op(0x24)  # global.set rt.__stack_pointer
        uleb(self.code, 2)

    def emit_block(self, j: int) -> int:
        # block j's code; where it ends with a br to the block structured emission places right
        # after it (its one forward edge, from its immediate dominator), that block, for do_tree
        # to emit next, else -1
        self.cur = j
        code = self.fn.blocks[j].code
        for n in range(len(code)):
            i = code[n]
            if n == len(code) - 1 and i.op == "br" and self.structured and i.targets[0] in self.bindex:
                target = self.bindex[i.targets[0]]
                if self.tree_pos[target] > self.tree_pos[j] and not self.tree_merge[target]:
                    self.move_phis(i.targets[0])
                    return target
            if i.is_invoke():
                self.invoke(i)
            else:
                self.inst(i)
        return -1

    def structure(self, fn: Func) -> bool:
        # Structured control flow (Ramsey, "Beyond Relooper", ICFP 2022). For a reducible CFG,
        # blocks follow the dominator tree: a loop header opens a loop that its back edges
        # continue; a node with two or more forward edges into it (a merge node) follows a block
        # that they leave; any other node's code is placed at its one forward edge. False where an
        # edge leaves mid-block or the CFG is irreducible (a generator's resume points): goto's
        # dispatcher then serves its back edges.
        n = len(fn.blocks)
        if n == 0:
            return False
        succ: list[list[int]] = []
        for j in range(n):
            out: list[int] = []
            code = fn.blocks[j].code
            for k in range(len(code)):
                i = code[k]
                if i.op == "phi" or (len(i.targets) == 0 and i.op != "check"):
                    continue
                if k != len(code) - 1:
                    return False
                if i.op == "check":
                    key = i.fields.get("key", "") or i.fields.get("message", "")
                    if key not in fn.cold or fn.cold[key] not in self.bindex:
                        return False
                    out.append(self.bindex[fn.cold[key]])
                for t in i.targets:
                    if t not in self.bindex:
                        return False
                    out.append(self.bindex[t])
            succ.append(out)
        # reverse postorder from the entry
        seen = [False] * n
        nxt = [0] * n
        post: list[int] = []
        stack = [0]
        seen[0] = True
        while len(stack) > 0:
            u = stack[len(stack) - 1]
            if nxt[u] < len(succ[u]):
                v = succ[u][nxt[u]]
                nxt[u] += 1
                if not seen[v]:
                    seen[v] = True
                    stack.append(v)
            else:
                post.append(u)
                stack.pop()
        rpo: list[int] = []
        for k in range(len(post) - 1, -1, -1):
            rpo.append(post[k])
        pos = [-1] * n
        for k in range(len(rpo)):
            pos[rpo[k]] = k
        preds: list[list[int]] = [[] for _ in range(n)]
        for u in rpo:
            for v in succ[u]:
                preds[v].append(u)
        # immediate dominators (Cooper, Harvey and Kennedy's iteration)
        idom = [-1] * n
        idom[0] = 0
        changed = True
        while changed:
            changed = False
            for k in range(1, len(rpo)):
                u = rpo[k]
                new = -1
                for p in preds[u]:
                    if idom[p] < 0:
                        continue
                    if new < 0:
                        new = p
                        continue
                    a = p
                    b = new
                    while a != b:
                        while pos[a] > pos[b]:
                            a = idom[a]
                        while pos[b] > pos[a]:
                            b = idom[b]
                    new = a
                if new != idom[u]:
                    idom[u] = new
                    changed = True
        header = [False] * n
        forward = [0] * n
        for u in rpo:
            for v in succ[u]:
                if pos[v] <= pos[u]:
                    w = u
                    while w != v and w != 0:
                        w = idom[w]
                    if w != v:
                        return False  # a loop entered other than through its header
                    header[v] = True
                else:
                    forward[v] += 1
        children: list[list[int]] = [[] for _ in range(n)]
        for k in range(1, len(rpo)):
            children[idom[rpo[k]]].append(rpo[k])
        self.tree_pos = pos
        self.tree_header = header
        self.tree_merge = [forward[v] >= 2 for v in range(n)]
        self.tree_children = children
        return True

    def do_tree(self, root: int) -> None:
        # root's subtree of the dominator tree: each node's code within the blocks that its
        # merge-node children follow, the latest outermost, inside its loop if it heads one
        # (Ramsey's doTree and nodeWithin). Pending work is a stack, not recursion: a long chain
        # of blocks, or of merge nodes as a sequence of if statements makes, nests no Python calls
        # (emit_block passes on the target of a block's final br, which it does not emit).
        # Work items: [0, x] a subtree; [1, x, n, k] x within its merge children nodes[n][k:];
        # [2, c] after the block that merge child c follows; [3] after a loop.
        nodes: list[list[int]] = []
        work: list[list[int]] = [[0, root]]
        while work:
            item = work.pop()
            if item[0] == 0:
                x = item[1]
                merges: list[list[int]] = []
                for c in self.tree_children[x]:
                    if self.tree_merge[c]:
                        merges.append([self.tree_pos[c], c])
                merges.sort()
                order: list[int] = []
                for k in range(len(merges) - 1, -1, -1):
                    order.append(merges[k][1])
                nodes.append(order)
                if self.tree_header[x]:
                    self.op(0x03)
                    self.op(VOID)
                    self.ctx_kind.append(1)
                    self.ctx_node.append(x)
                    work.append([3])
                work.append([1, x, len(nodes) - 1, 0])
            elif item[0] == 1:
                x = item[1]
                within = nodes[item[2]]
                k = item[3]
                if k == len(within):
                    tail = self.emit_block(x)
                    if tail >= 0:
                        work.append([0, tail])
                    continue
                self.op(0x02)
                self.op(VOID)
                self.ctx_kind.append(2)
                self.ctx_node.append(within[k])
                work.append([2, within[k]])
                work.append([1, x, item[2], k + 1])
            elif item[0] == 2:
                self.ctx_kind.pop()
                self.ctx_node.pop()
                self.op(0x0B)
                work.append([0, item[1]])
            else:
                self.ctx_kind.pop()
                self.ctx_node.pop()
                self.op(0x0B)

    def br_to(self, kind: int, node: int, extra_depth: int) -> None:
        for k in range(len(self.ctx_kind) - 1, -1, -1):
            if self.ctx_kind[k] == kind and self.ctx_node[k] == node:
                self.op(0x0C)
                uleb(self.code, len(self.ctx_kind) - 1 - k + extra_depth)
                return
        raise Refused(f"no enclosing construct for {self.fn.blocks[node].label} in {self.fn.name}")

    def move_phis(self, label: str) -> None:
        # from block self.cur, to label: its phis' values, all read, then all set
        phis = self.phis.get(label, [])
        here = self.fn.blocks[self.cur].label
        for p in phis:
            k = p.targets.index(here) if here in p.targets else -1
            if k < 0:
                raise Refused(f"phi in {label} without a value from {here}")
            self.push(p.args[k], value_ll(p.t))
        for j in range(len(phis) - 1, -1, -1):
            if phis[j].t == BIG:
                self.set(self.locals[phis[j].res[0] + HI])
            self.set(self.locals[phis[j].res[0]])

    def goto(self, label: str, extra_depth: int) -> None:
        # from block self.cur, to label: its phis' values (all read, then all set), then a br
        if label not in self.bindex:
            raise Refused(f"branch to unknown block {label}")
        target = self.bindex[label]
        self.move_phis(label)
        if self.structured:
            if self.tree_pos[target] <= self.tree_pos[self.cur]:
                self.br_to(1, target, extra_depth)  # a back edge: continue its loop
            elif self.tree_merge[target]:
                self.br_to(2, target, extra_depth)  # leave the block that the node follows
            else:
                # this is the node's one forward edge, from its immediate dominator: its code is here
                for _ in range(extra_depth):
                    self.ctx_kind.append(0)
                    self.ctx_node.append(-1)
                here_block = self.cur
                self.do_tree(target)
                self.cur = here_block
                for _ in range(extra_depth):
                    self.ctx_kind.pop()
                    self.ctx_node.pop()
            return
        n = len(self.fn.blocks)
        if target == self.cur + 1 and extra_depth == 0:
            return  # the successor follows immediately after this block
        if target > self.cur:
            self.op(0x0C)
            uleb(self.code, target - self.cur - 1 + extra_depth)
        else:
            if self.dispatch_local < 0:
                self.dispatch_local = self.scratch(I32)
            self.i32c(target)
            self.set(self.dispatch_local)
            self.op(0x0C)
            uleb(self.code, n - 1 - self.cur + extra_depth)

    def call_import(self, imp: Import, args: list[Operand]) -> None:
        if len(args) != len(imp.ll) - 1:
            raise Refused(f"call of {imp.sym} with {len(args)} arguments")
        if imp.sret:
            self.sret_address()
        for j in range(len(args)):
            self.push(args[j], imp.ll[j + 1])
        self.call_op(0x10)
        uleb(self.code, self.fnindex[imp.sym])

    def invoke(self, i: Inst) -> None:
        # Finalized invokes have explicit normal and unwind successors. Catch the
        # runtime's Python tag alone; a host exception or a Wasm trap must escape.
        if "exceptions" not in self.m.attrs or len(i.targets) != 2:
            raise Refused(f"invalid exception edges on {i.op}")
        pad = self.bindex.get(i.targets[1], -1)
        if pad < 0 or not self.fn.blocks[pad].code or self.fn.blocks[pad].code[0].op != "landing":
            raise Refused(f"invoke without a landing at {i.targets[1]}")
        if self.standard_exceptions:
            self.op(0x02)  # block (result i32): receives the caught exception pointer
            self.op(I32)
            self.op(0x1F)  # try_table, no results, one catch of tag 0 to the block
            self.op(VOID)
            self.op(1)
            self.op(0)  # catch (payload only)
            self.op(0)  # tag index
            self.op(0)  # enclosing block depth, relative to the try_table
            self.inst(i)
            self.op(0x0B)
            self.goto(i.targets[0], 1)
            self.op(0x0B)
        else:
            self.op(0x06)  # legacy try/catch for early Node 22 releases
            self.op(VOID)
            self.inst(i)
            self.op(0x07)
            uleb(self.code, 0)
        self.set(self.exception_local)
        # Both runtime C calls and emitted tuple frames use this linear stack.
        # Unwinding Wasm activation records alone leaves its global at the throw site.
        self.get(self.handler_stack)
        self.op(0x24)
        uleb(self.code, 2)
        if self.standard_exceptions:
            self.goto(i.targets[1], 0)
        else:
            self.goto(i.targets[1], 1)
            self.op(0x0B)
            self.goto(i.targets[0], 0)

    def result(self, i: Inst, k: int, t: str) -> None:
        lo = self.define(i.res[k], t)
        if t == BIG:
            self.set(self.locals[i.res[k] + HI])  # (the stack holds lo, then hi)
        self.set(lo)

    def sret_address(self) -> None:
        # the 16 bytes of this function's frame where the runtime returns a promoting int
        self.get(self.frame_local)
        self.i32c(self.fn.tuple_offsets[SRET])
        self.op(0x6A)

    def push_half(self, a: Operand, half: int) -> None:
        # one word of a promoting int: lo (0), an i64, or hi (1), a pointer
        if a.v in ("null", "zeroinitializer"):
            if half == 0:
                self.i64c(0)
            else:
                self.i32c(0)
            return
        name = a.v + HI if half == 1 else a.v
        if not a.v.startswith("%") or a.v in self.fn.slots or a.v + HI not in self.locals:
            raise Refused(f"value {a.v} used before it is defined")
        self.get(self.locals[name])

    def address(self, a: Operand) -> None:
        # a computed address (an i32 value)
        self.push(a, "ptr")

    def inst(self, i: Inst) -> None:
        self.line = i.line
        size = self.spill(i)
        self.operation(i)
        self.release(size)

    def operation(self, i: Inst) -> None:
        op = i.op
        if op == "phi":
            return
        if op == "rt":
            key = i.fields.get("entry", "")
            if key in INLINE_RECURSION:
                self.recursion_op(i, key)
                return
            if key == "fabs":
                self.push(i.args[0], "double")
                self.op(0x99)  # (f64.abs)
                self.result(i, 0, "float")
                return
            if key == "fdiv" or key == "m.sqrt":
                # the IEEE 754 instruction, calling the runtime only where Python raises: for a zero
                # divisor (ZeroDivisionError) or a number below zero (a math domain error)
                imp = self.runtime(key)
                self.push(i.args[-1], "double")
                self.op(0x44)
                self.code.extend(float_bytes("0.0"))
                self.op(0x61 if key == "fdiv" else 0x63)  # (f64.eq, f64.lt)
                self.op(0x04)
                self.op(F64)
                self.call_import(imp, i.args)
                self.op(0x05)
                for a in i.args:
                    self.push(a, "double")
                self.op(0xA3 if key == "fdiv" else 0x9F)  # (f64.div, f64.sqrt)
                self.op(0x0B)
                self.result(i, 0, "float")
                return
            if key == "memmove":
                # memmove(dst, src, n, volatile): Wasm's bulk copy also allows overlap
                self.push(i.args[0], "ptr")
                self.push(i.args[1], "ptr")
                self.push(i.args[2], "i64")
                self.op(0xA7)  # (i32.wrap_i64)
                self.code.extend(b"\xfc\x0a\x00\x00")  # (memory.copy 0 0)
                return
            imp = self.runtime(self.rt_key(i))
            args = i.args
            hole = int(i.fields.get("hole", "0"))
            if hole > 0 and (key == "dict.new" or key == "set.new"):
                h = self.m.holes.get(hole, "")
                kind = self.m.keykinds.get(h, "0") if h != "" else "0"
                args = [key_kind_operand(kind)] + args[1:]
            self.call_import(imp, args)
            if imp.sret:
                if len(i.res) > 0:
                    self.sret_address()
                    self.mem(0x29, 3, 0)  # i64.load: lo
                    self.sret_address()
                    self.mem(0x28, 2, 8)  # i32.load: hi
                    self.result(i, 0, BIG)
            elif imp.ll[0] != "void":
                if len(i.res) == 0:
                    self.op(0x1A)
                else:
                    self.set(self.local(i.res[0], wasm_type(imp.ll[0])))
        elif op in ("call", "icall"):
            args = i.args
            if op == "icall":
                if not args or args[0].t != "%ptr" or not i.t:
                    raise Refused("invalid indirect call signature")
                args = args[1:]
            for a in args:
                if a.t != "None":
                    self.push(a, value_ll(a.t))
            if op == "icall":
                self.indirect_calls = True
                params = [w for a in args if a.t != "None" for w in wasm_types(a.t)]
                results: list[int] = [] if i.t == "None" else wasm_types(i.t)
                self.push(i.args[0], "ptr")
                self.call_op(0x11)  # call_indirect expects the index after the arguments
                uleb(self.code, self.types.of(params, results))
                uleb(self.code, 0)
            else:
                callee = i.fields.get("callee", "")
                if callee not in self.fnindex:
                    raise Refused(f"call of {callee}")
                self.call_op(0x10)
                uleb(self.code, self.fnindex[callee])
            if i.t != "None" and i.t != "":
                if len(i.res) == 0:
                    self.op(0x1A)
                else:
                    self.result(i, 0, i.t)
        elif op in ("gen.promise", "gen.resume", "gen.drop"):
            if len(i.args) != 1 or i.args[0].t not in self.generator_handles:
                raise Refused(f"unknown generator producer in {self.fn.name}")
            self.push(i.args[0], "ptr")
            if op == "gen.promise":
                self.result(i, 0, "%ptr")
            elif op == "gen.drop":
                self.i64c(GENDONE)
                self.mem(0x37, 3, GENSTATE * 8)
                # (then released: resumed at position 0, split_generator's wasm.release)
                self.push(i.args[0], "ptr")
                self.i64c(0)
                self.mem(0x37, 3, promise_words(self.m) * 8)
                self.push(i.args[0], "ptr")
                self.push(i.args[0], "ptr")
                self.mem(0x28, 2, (promise_words(self.m) + 1) * 8)
                self.call_op(0x11)
                uleb(self.code, self.types.of([I32], []))
                uleb(self.code, 0)
            else:
                self.push(i.args[0], "ptr")
                self.mem(0x28, 2, (promise_words(self.m) + 1) * 8)
                self.call_op(0x11)  # call_indirect (frame) using this instance's producer
                uleb(self.code, self.types.of([I32], []))
                uleb(self.code, 0)
        elif op == "init":
            callee = "@init." + i.fields.get("module", "")
            if callee not in self.fnindex:
                raise Refused(f"module init {callee}")
            self.call_op(0x10)
            uleb(self.code, self.fnindex[callee])
        elif op == "keep":
            # (no instruction: its operand's use keeps it in the frame of each collecting call
            # before it, spill_sets, as LLVM's empty asm keeps it in a register or stack slot)
            pass
        elif op == "cast":
            # (a cast reads its operand at another type of the same LLVM type: no instruction)
            self.push(i.args[0], value_ll(i.t))
            self.result(i, 0, i.t)
        elif op in WORD_READS:
            # (machine_ir: a load of the object's word k, at the op's type)
            ll = value_ll(i.t)
            self.address(i.args[0])
            self.mem(access(ll)[0], access(ll)[2], 8 * WORD_READS[op])
            self.result(i, len(i.res) - 1, i.t)
        elif op == "empty.kind":
            # a fresh empty dict's or set's key kind, its second word, as finalization resolved it
            hole = int(i.fields.get("hole", "0"))
            t = self.m.holes.get(hole, "") if hole > 0 else i.args[0].t
            kind = self.m.builtkinds.get(t, "") if t != "" else "0"
            self.address(i.args[0])
            self.i32c(8)
            self.op(0x6A)
            self.set(self.local(i.res[0], I32))
            self.get(self.locals[i.res[0]])
            self.push(key_kind_operand(kind), "i64")
            self.mem(0x37, 3, 0)
        elif op == "ret":
            if len(i.args) > 0 and i.args[0].v in self.fn.tuple_offsets:
                raise Refused(f"return of frame slot {i.args[0].v}")
            self.restore_frame()
            if len(i.args) > 0:
                self.push(i.args[0], value_ll(i.args[0].t))
            self.op(0x0F)
        elif op == "ret.none":
            self.restore_frame()
            if self.fn.ret == "dyn":
                # (None as a dynamic value: its constant box, as lowering returns it)
                if "@pys_dyn_none_box" not in self.rtdata_globals:
                    raise Refused("a dynamic None without the runtime's box (rtdata pys_dyn_none_box)")
                self.code.append(0x23)  # global.get rt.pys_dyn_none_box
                uleb(self.code, self.rtdata_globals["@pys_dyn_none_box"])
            elif self.fn.ret != "None":
                self.i32c(0)
            self.op(0x0F)
        elif op == "br":
            self.goto(i.targets[0], 0)
        elif op == "cbr":
            self.push(i.args[0], "i1")
            self.op(0x04)
            self.op(VOID)
            self.goto(i.targets[0], 1)
            self.op(0x05)
            self.goto(i.targets[1], 1)
            self.op(0x0B)
            self.op(0x00)
        elif op == "check":
            key = i.fields.get("key", "") or i.fields.get("message", "")
            if key not in self.fn.cold:
                raise Refused(f"check without a cold block ({key})")
            self.push(i.args[0], "i1")
            self.op(0x04)
            self.op(VOID)
            self.goto(self.fn.cold[key], 1)
            self.op(0x0B)
            self.goto(i.targets[0], 0)
        elif op == "switch":
            for j in range(1, len(i.args)):
                self.push(i.args[0], "i64")
                self.push(i.args[j], "i64")
                self.op(0x51)
                self.op(0x04)
                self.op(VOID)
                self.goto(i.targets[j], 1)
                self.op(0x0B)
            self.goto(i.targets[0], 0)
        elif op == "raise":
            self.call_import(self.runtime("raise"), i.args)
            self.op(0x00)
        elif op == "throw":
            self.call_import(self.runtime("throw"), i.args)
            self.op(0x00)
        elif op == "exc.match":
            self.call_import(self.runtime("exc.in"), i.args)
            self.op(0x50)  # i64.eqz, i32.eqz: runtime membership != 0
            self.op(0x45)
            self.result(i, 1, "bool")
        elif op == "landing":
            if len(i.args) != 1 or len(i.targets) != 1:
                raise Refused("invalid landing operands or target")
            slot = self.slot_target(i.args[0])
            if self.exception_local < 0:
                raise Refused("landing requires an invoke and an exception slot")
            if i.args[0].v in self.fn.generator_exceptions:
                self.address(i.args[0])
                self.get(self.exception_local)
                self.mem(0x36, 2, 0)
            elif slot >= 0 and self.ltypes[slot] == I32:
                self.get(self.exception_local)
                self.set(slot)
            else:
                raise Refused("landing requires an invoke and an exception slot")
            self.goto(i.targets[0], 0)
        elif op == "unreachable":
            self.op(0x00)
        elif op == "ovf":
            self.overflow(i)
        elif op == "num.cmp" or op == "int.ucmp" or op == "ptr.cmp":
            self.compare(i)
        elif op == "scalar.bin":
            self.binary(i)
        elif op == "scalar.cmp":
            self.scalar_cmp(i)
        elif op == "scalar.cast":
            self.cast(i)
        elif op == "num.cast":
            a = i.args[0]
            if i.t == "int":
                self.push(a, "i1")
                self.op(0xAD)
            elif a.t == "bool":
                self.push(a, "i1")
                self.op(0xB8)  # (f64.convert_i32_u)
            else:
                self.push(a, "i64")
                self.op(0xB9)  # (f64.convert_i64_s)
            self.result(i, 0, i.t)
        elif op == "select" and i.t == BIG:
            for half in (0, 1):
                self.push_half(i.args[1], half)
                self.push_half(i.args[2], half)
                self.push(i.args[0], "i1")
                self.op(0x1B)
            self.result(i, 0, BIG)
        elif op in ("big.make", "big.lo", "big.hi"):
            # (lowering's insertvalue and extractvalue: a promoting int's two words)
            if op == "big.make":
                self.push(i.args[0], "i64")
                self.push(i.args[1], "ptr")
                self.result(i, len(i.res) - 1, BIG)
            else:
                self.push_half(i.args[0], 0 if op == "big.lo" else 1)
                self.result(i, 0, "int" if op == "big.lo" else "%ptr")
        elif op == "select":
            ll = value_ll(i.t)
            self.push(i.args[1], ll)
            self.push(i.args[2], ll)
            self.push(i.args[0], "i1")
            self.op(0x1B)
            self.result(i, 0, i.t)
        elif op == "slot.pack":
            a = i.args[0]
            if a.t == "float":
                self.push(a, "double")
                self.op(0xBD)
            elif a.t == "bool":
                self.push(a, "i1")
                self.op(0xAD)
            elif a.t == "int":
                self.push(a, "i64")
            else:
                self.push(a, "ptr")
                self.op(0xAD)
            self.set(self.local(i.res[0], I64))
        elif op == "slot.unpack":
            self.push(i.args[0], "i64")
            if i.t == "float":
                self.op(0xBF)
            elif i.t == "bool" or value_ll(i.t) == "ptr":
                self.op(0xA7)  # i32.wrap_i64
                if i.t == "bool":
                    self.i32c(1)
                    self.op(0x71)  # trunc i64 to i1
            self.result(i, 0, i.t)
        elif op == "mem.load" or op == "mach.load" or op == "gen.value":
            self.load(i)  # (gen.value: the mach.load of a promise's word, an int or a packed slot's i64)
        elif op == "mem.store" or op == "mach.store":
            self.store(i)
        elif op == "mach.addr":
            self.address(i.args[0])
            element = i.fields.get("element", "")
            if element.endswith(".header") and element[:-7] in CONTAINER_HEADERS:
                members = [lt(t) for t in CONTAINER_HEADERS[element[:-7]]]
                key = i.args[1].v
                if key not in [str(k) for k in range(len(members))]:
                    raise Refused(f"field {key} of {element}")
                self.i32c(self.member_offset(members, int(key)))
            elif element in RECORD_ELEMENTS:
                # field k of runtime.c's DynType or ReflRec (maddr("dyntype" or "classrec", t, k)),
                # at wasm32's offset (RTRECORDS)
                record = RECORD_ELEMENTS[element]
                fs = RTRECORDS[record].split()
                key = i.args[1].v
                if key not in [str(k) for k in range(len(fs))]:
                    raise Refused(f"field {key} of {element}")
                self.i32c(rt_record_offset(record, fs[int(key)], PTR))
            else:
                if element not in ("int", "%ptr", "%byte"):
                    raise Refused(f"mach.addr element {element}")
                self.push(i.args[1], "i64")
                self.op(0xA7)
                self.i32c(access(lt(element))[3])
                self.op(0x6C)
            self.op(0x6A)
            self.set(self.local(i.res[0], I32))
        elif op == "field.addr":
            c = i.args[0].t
            offset = self.field_offset(c, int(i.fields.get("index", "0")))
            self.address(i.args[0])
            self.i32c(offset)
            self.op(0x6A)
            self.set(self.local(i.res[0], I32))
        elif op == "alloc.fixed":
            if i.t.startswith("tuple[") or i.t.startswith("ftuple["):
                size = 8 * tslots(i.t)
            elif i.t in self.m.classes:
                size = self.struct_size(i.t)
            else:
                raise Refused(f"allocation of {i.t}")
            imp = self.alloc_import()
            self.i64c(size)
            self.call_op(0x10)
            uleb(self.code, self.fnindex[imp.sym])
            self.set(self.local(i.res[0], I32))
        elif op == "tuple.load" or op == "tuple.store":
            # a fixed tuple's slot k: an i64 at its address plus 8 k (lowering's tuple.load/store)
            self.address(i.args[0])
            if op == "tuple.load":
                self.mem(0x29, 3, 8 * int(i.fields.get("index", "0")))
                self.set(self.local(i.res[1], I64))
            else:
                self.push(i.args[1], "i64")
                self.mem(0x37, 3, 8 * int(i.fields.get("index", "0")))
        elif op == "vtuple.make":
            # runtime.c's VTuple: its length, a null identity companion (the allocation is
            # zeroed), then each item in an 8-byte slot, stored at its own type (a bool widened)
            p = self.local(i.res[0], I32)
            imp = self.alloc_import()
            self.i64c(VTUPLE_ITEMS_AT + 8 * len(i.args))
            self.call_op(0x10)
            uleb(self.code, self.fnindex[imp.sym])
            self.set(p)
            self.get(p)
            self.i64c(len(i.args))
            self.mem(0x37, 3, rt_record_offset("VTuple", "len", PTR))
            for k in range(len(i.args)):
                v = i.args[k]
                ll = "i64" if v.t == "bool" else value_ll(v.t)
                self.get(p)
                self.push(v, ll)
                self.mem(access(ll)[1], access(ll)[2], VTUPLE_ITEMS_AT + 8 * k)
        elif op == "list.load":
            self.address(i.args[0])
            self.mem(0x28, 2, LIST_ITEMS_AT)  # (List.a)
            self.push(i.args[1], "i64")
            self.op(0xA7)
            self.i32c(3)
            self.op(0x74)
            self.op(0x6A)
            self.mem(0x29, 3, 0)
            self.set(self.local(i.res[0], I64))
        elif op == "list.store":
            self.address(i.args[0])
            self.mem(0x28, 2, LIST_ITEMS_AT)
            self.push(i.args[1], "i64")
            self.op(0xA7)
            self.i32c(3)
            self.op(0x74)
            self.op(0x6A)
            self.push(i.args[2], "i64")
            self.mem(0x37, 3, 0)
        else:
            raise Refused(f"operation {op}")

    def recursion_op(self, i: Inst, key: str) -> None:
        state = 1  # (global 1: rt.pys_recursion_state's address)
        if key == "recursion.depth":
            self.code.append(0x23)
            uleb(self.code, state)
            self.mem(0x29, 3, 0)
            self.result(i, 0, "int")
        elif key == "recursion.restore":
            self.code.append(0x23)
            uleb(self.code, state)
            self.push(i.args[0], "i64")
            self.mem(0x37, 3, 0)
        elif key == "recursion.enter":
            # the depth; past the limit, RecursionError; else depth + 1, stored and returned.
            # closed recursion (a closed function) restores it at each return, as its callers'
            # depth words in registers do (lowering's rdpass)
            d = self.scratch(I64)
            self.code.append(0x23)
            uleb(self.code, state)
            self.mem(0x29, 3, 0)
            self.set(d)
            self.get(d)
            self.code.append(0x23)
            uleb(self.code, state)
            self.mem(0x29, 3, 8)
            self.op(0x59)  # (i64.ge_s)
            self.op(0x04)
            self.op(VOID)
            self.call_op(0x10)
            uleb(self.code, self.fnindex[self.runtime("recursion.error").sym])
            self.op(0x00)
            self.op(0x0B)
            self.code.append(0x23)
            uleb(self.code, state)
            self.get(d)
            self.i64c(1)
            self.op(0x7C)
            self.mem(0x37, 3, 0)
            if "closed" in self.fn.attrs:
                self.depth_local = d
            self.get(d)
            self.i64c(1)
            self.op(0x7C)
            if len(i.res) > 0:
                self.result(i, 0, "int")
            else:
                self.op(0x1A)
        else:
            raise Refused(f"runtime {key}")

    def restore_frame(self) -> None:
        if self.frame_local >= 0:
            self.get(self.frame_local)
            self.i32c((self.fn.frame_bytes + 15) // 16 * 16)
            self.op(0x6A)
            self.op(0x24)
            uleb(self.code, 2)
        if self.depth_local >= 0:
            self.code.append(0x23)
            uleb(self.code, 1)
            self.get(self.depth_local)
            self.mem(0x37, 3, 0)

    def overflow(self, i: Inst) -> None:
        a = self.local("overflow.left", I64) if self.compact_locals else self.scratch(I64)
        b = self.local("overflow.right", I64) if self.compact_locals else self.scratch(I64)
        v = self.local(i.res[1], I64)
        f = self.local(i.res[2], I32)
        self.push(i.args[0], "i64")
        self.set(a)
        self.push(i.args[1], "i64")
        self.set(b)
        o = i.operator
        if o == "+" or o == "-":
            self.get(a)
            self.get(b)
            self.op(0x7C if o == "+" else 0x7D)
            self.set(v)
            # overflow: the sign of ((a ^ v) & (b ^ v)) for +, ((a ^ b) & (a ^ v)) for -
            self.get(a)
            self.get(v)
            self.op(0x85)
            if o == "+":
                self.get(b)
                self.get(v)
            else:
                self.get(a)
                self.get(b)
            self.op(0x85)
            self.op(0x83)
            self.i64c(0)
            self.op(0x53)  # (i64.lt_s)
            self.set(f)
        elif o == "*":
            self.get(a)
            self.get(b)
            self.op(0x7E)
            self.set(v)
            # a == -1: b == MIN; a == 0: none; else v / a != b
            self.i32c(0)
            self.set(f)
            self.get(a)
            self.op(0x50)  # (i64.eqz)
            self.op(0x45)  # (i32.eqz)
            self.op(0x04)
            self.op(VOID)
            self.get(a)
            self.i64c(-1)
            self.op(0x51)
            self.op(0x04)
            self.op(VOID)
            self.get(b)
            self.i64c(-9223372036854775808)
            self.op(0x51)
            self.set(f)
            self.op(0x05)
            self.get(v)
            self.get(a)
            self.op(0x7F)  # (i64.div_s)
            self.get(b)
            self.op(0x52)
            self.set(f)
            self.op(0x0B)
            self.op(0x0B)
        else:
            raise Refused(f"ovf {o}")

    def compare(self, i: Inst) -> None:
        a = i.args[0]
        o = i.operator
        if i.op == "ptr.cmp":
            self.push(a, "ptr")
            self.push(i.args[1], "ptr")
            self.op(0x46 if o == "==" else 0x47 if o == "!=" else refuse_op(i))
        elif i.op == "int.ucmp":
            self.push(a, "i64")
            self.push(i.args[1], "i64")
            self.op(int_cmp(o, True))
        elif a.t == "float":
            self.push(a, "double")
            self.push(i.args[1], "double")
            self.op(float_cmp(o))
        elif a.t == "int":
            self.push(a, "i64")
            self.push(i.args[1], "i64")
            self.op(int_cmp(o, False))
        else:
            raise Refused(f"num.cmp of {a.t}")
        self.result(i, 0, "bool")

    def binary(self, i: Inst) -> None:
        ll = value_ll(i.args[0].t)
        o = i.operator
        for a in i.args:
            self.push(a, ll)
        if ll not in BINARY_OPS or o not in BINARY_OPS[ll] or (o == "fneg") != (len(i.args) == 1):
            raise Refused(f"scalar.bin {o} of {ll}")
        self.op(BINARY_OPS[ll][o])
        self.result(i, 0, i.t)

    def cast(self, i: Inst) -> None:
        # LLVM's cast i.operator from the operand's LLVM type to the result's
        a = i.args[0]
        src = value_ll(a.t)
        dst = value_ll(i.t)
        key = f"{i.operator} {src} {dst}"
        table = CAST_CODES
        # (fptosi: i64.trunc_sat_f64_s, which does not trap where LLVM's result is poison, as
        # llc's lowering does not)
        if key not in table:
            raise Refused(f"scalar.cast {key}")
        self.push(a, src)
        codes = table[key]
        if key == "sext i1 i64":
            # (0 - zext: -1 for true)
            self.op(0xAD)
            k = self.scratch(I64)
            self.set(k)
            self.i64c(0)
            self.get(k)
            self.op(0x7D)
        else:
            for b in codes:
                self.op(b)
        self.result(i, 0, i.t)

    def scalar_cmp(self, i: Inst) -> None:
        ll = value_ll(i.args[0].t)
        o = i.operator
        for a in i.args:
            self.push(a, ll)
        if ll == "i64" and o in ICMP_OPERATORS:
            self.op(int_cmp(ICMP_OPERATORS[o], False))
        elif ll == "i64" and o in UCMP_OPERATORS:
            self.op(int_cmp(UCMP_OPERATORS[o], True))
        elif (ll == "i1" or ll == "ptr") and (o == "eq" or o == "ne"):
            self.op(0x46 if o == "eq" else 0x47)
        elif ll == "i32" and o in I32_CMP:
            self.op(I32_CMP[o])  # a C int, such as memcmp's result
        elif ll == "double" and o in FCMP_OPS:
            self.op(FCMP_OPS[o])
        else:
            raise Refused(f"scalar.cmp {o} of {ll}")
        self.result(i, 0, "bool")

    def slot_target(self, a: Operand) -> int:
        # the local of the slot an address operand names, or -1 for a memory address
        if a.v in self.fn.slots:
            return self.locals[a.v]
        return -1

    def load(self, i: Inst) -> None:
        a = i.args[0]
        k = self.slot_target(a)
        ll = value_ll(i.t)
        if i.t == BIG:
            if k >= 0:
                self.get(k)
                self.get(self.locals[a.v + HI])
            else:
                for at, opcode, align in ((0, 0x29, 3), (8, 0x28, 2)):
                    if a.v.startswith("@") and a.v in self.m.globals:
                        self.code.extend(b"\x23\x00")  # global.get env.data
                        self.mem(opcode, align, self.addr[a.v] + at)
                    else:
                        self.address(a)
                        self.mem(opcode, align, at)
            self.result(i, 0, BIG)
            return
        if k >= 0:
            self.get(k)
        elif a.v.startswith("@") and a.v in self.m.globals:
            self.code.append(0x23)
            uleb(self.code, 0)
            self.mem(access(ll)[0], access(ll)[2], self.addr[a.v])
        else:
            self.address(a)
            self.mem(access(ll)[0], access(ll)[2], 0)
        self.result(i, 0, i.t)

    def store(self, i: Inst) -> None:
        a = i.args[0]
        v = i.args[1]
        k = self.slot_target(a)
        ll = value_ll(v.t)
        if v.t == BIG:
            if k >= 0:
                self.push(v, BIG_LL)
                self.set(self.locals[a.v + HI])
                self.set(k)
                return
            for half, opcode, align in ((0, 0x37, 3), (1, 0x36, 2)):
                if a.v.startswith("@") and a.v in self.m.globals:
                    self.code.extend(b"\x23\x00")  # global.get env.data
                    self.push_half(v, half)
                    self.mem(opcode, align, self.addr[a.v] + 8 * half)
                else:
                    self.address(a)
                    self.push_half(v, half)
                    self.mem(opcode, align, 8 * half)
            return
        if k >= 0:
            self.push(v, wasm_ll(self.ltypes[k], ll))
            self.set(k)
            return
        if a.v.startswith("@") and a.v in self.m.globals:
            self.code.append(0x23)
            uleb(self.code, 0)
            self.push(v, ll)
            self.mem(access(ll)[1], access(ll)[2], self.addr[a.v])
        else:
            self.address(a)
            self.push(v, ll)
            self.mem(access(ll)[1], access(ll)[2], 0)

    # -- class layouts, as wasm32's data layout places their LLVM members --
    def members(self, c: str) -> list[str]:
        if c not in self.m.classes:
            raise Refused(f"layout of {c}")
        d = self.m.classes[c]
        # Older IR reserved a pointer per LP64 header word and copied eight
        # bytes into each. Using that layout on wasm32 overwrites user fields.
        if d.legacy_header:
            raise Refused(f"legacy container header of {c}")
        if c not in self.layouts:   # (made once a class: field.addr reads it for each field it addresses)
            self.layouts[c] = [lt(t) for t in d.ftypes] + ["i1" for _ in range(d.nflag)] + ["ptr" for _ in range(d.nbox)]
        return self.layouts[c]

    def field_offset(self, c: str, k: int) -> int:
        ms = self.members(c)
        if k < 0 or k >= len(ms):
            raise Refused(f"field {k} of {c}")
        return self.member_offset(ms, k)

    def member_offset(self, ms: list[str], k: int) -> int:
        at = 0
        for j in range(k + 1):
            size, align = size_align(ms[j])
            at = (at + align - 1) // align * align
            if j < k:
                at += size
        return at

    def struct_size(self, c: str) -> int:
        at = 0
        most = 1
        for t in self.members(c):
            size, align = size_align(t)
            at = (at + align - 1) // align * align + size
            most = max(most, align)
        return max(most, (at + most - 1) // most * most)

    def install_callbacks(self) -> None:
        # Start runs once after the data segment is installed. Append the program's
        # passive element segment after the reactor's own C function pointers.
        self.code.extend(b"\xd0\x70")  # ref.null func
        self.i32c(len(self.callbacks))
        self.code.extend(b"\xfc\x0f\x00")  # table.grow 0
        self.local_op(0x21, 0)
        self.get(0)
        self.i32c(-1)
        self.op(0x46)  # i32.eq
        self.code.extend(b"\x04\x40\x00\x0b")  # if growth failed, trap before installing any callback
        self.get(0)
        self.i32c(0)
        self.i32c(len(self.callbacks))
        self.code.extend(b"\xfc\x0c\x00\x00")  # table.init 0 0
        j = 0
        for target in self.callbacks:
            for offset in self.callbacks[target]:
                self.code.extend(b"\x23\x00")  # global.get env.data
                self.get(0)
                self.i32c(j)
                self.op(0x6A)  # i32.add
                self.mem(0x36, 2, offset)  # i32.store
            j += 1
        if self.m.objects:
            self.register_table("pys_wasi_set_object_dispatch", self.object_rows, len(self.m.objects))
        if self.m.unequal or self.m.crossed:
            self.register_table("pys_wasi_set_dynamic_dispatch", self.dynamic_rows, len(self.m.objects))

    def register_table(self, sym: str, offset: int, count: int) -> None:
        self.code.extend(b"\x23\x00")  # global.get env.data
        self.i32c(offset)
        self.op(0x6A)
        self.i32c(count)
        self.call_op(0x10)
        uleb(self.code, self.fnindex[sym])

    def initializer(self) -> bytearray:
        if self.callbacks:
            self.code = bytearray([1, 1, I32])  # one local for the old table size
            self.install_callbacks()
        else:
            self.code = bytearray([0])
        for offset, sym in self.rtdata_refs:
            # (a constant's reference to the runtime's data: its address, which the runtime exports)
            self.code.extend(b"\x23\x00")  # global.get env.data
            self.code.append(0x23)  # global.get rt.SYMBOL
            uleb(self.code, self.rtdata_globals[sym])
            self.mem(0x36, 2, offset)  # i32.store
        if self.m.roots:
            # Start hands the reactor the table address. The loader relocates its
            # entries before pys_wasi_run uses them to initialize the collector.
            self.register_table("pys_wasi_set_global_roots", self.root_table, len(self.m.roots))
        if self.guest_roots:
            # Tell the reactor that this module's frames hold its references: it collects only then.
            self.call_op(0x10)
            uleb(self.code, self.fnindex["pys_wasi_set_guest_roots"])
        self.op(0x0B)
        out = bytearray()
        uleb(out, len(self.code))
        out.extend(self.code)
        return out

    # -- the module --
    def module(self) -> bytearray:
        attrs = self.m.attrs
        if "complete" not in attrs:
            raise Refused("a module that does not declare lowering's state (complete)")
        if attrs.get("version", TEXT_VERSION) != TEXT_VERSION:
            # (a text written for another version may mean something else: tools/typed_ir_text.py)
            raise Refused(f"a module text of version {attrs['version']}, where this emitter reads version {TEXT_VERSION}")
        for flag in ("rtmode", "extension", "debuglines"):
            if flag in attrs:
                raise Refused(f"module attribute {flag}")
        for table in ("unsupported",):
            if table in attrs and attrs[table] != "[]":
                raise Refused(f"module attribute {table}")
        if "dynamic" in attrs and "pys_dyn_none_box" not in self.m.rtdatas:
            self.m.rtdatas.append("pys_dyn_none_box")  # (None's box, which lowering names as it lowers)
        started = self.times.start()
        for fn in self.m.funcs:
            if "dynamic" in attrs and fn.attrs.get("kind", "def") == "def":
                identity_params(fn)
            addressed_slots(fn)
            self.times.safepoint(COLLECTING)
        self.funcs = generator_functions(self.m, self.generator_targets, self.generator_handles)
        self.rooted = self.rooted_functions()
        self.lay_out_data()
        self.collect_imports()
        # The runtime exports each data symbol's address as a global; the program imports those it
        # names after env.data, rt.pys_recursion_state and, with frames or handlers, rt.__stack_pointer.
        first = 3 if self.stack_frames or self.catches else 2
        for k in range(len(self.m.rtdatas)):
            self.rtdata_globals["@" + self.m.rtdatas[k]] = first + k
        tag_type = self.types.of([I32], []) if self.catches else -1
        for sym in self.import_order:
            self.fnindex[sym] = len(self.fnindex)
        own: list[int] = []
        for fn in self.funcs:
            kind = fn.attrs.get("kind", "def")
            callback = kind == "class" and fn.name in self.callbacks
            if (kind not in ("def", "block") and not callback) or "export" in fn.attrs or "extern" in fn.attrs:
                raise Refused(f"function {fn.name} of kind {kind}")
            params = [w for t in fn.ptypes if t != "None" for w in wasm_types(t)]
            results: list[int] = [] if fn.ret == "None" else wasm_types(fn.ret)
            own.append(self.types.of(params, results))
            self.fnindex[fn.name] = len(self.fnindex)
        if "@main.init" not in self.fnindex:
            raise Refused("no @main.init")
        if len(NO_NAMES) + len(NO_FIELDS) + len(NO_OPERANDS) > 0:
            raise RuntimeError("internal error: an instruction changed the lists all instructions start with")
        bodies: list[list[bytearray]] = []   # (each function's body, in parts)
        self.times.end("program.wasm.prepare", started)
        for fn in self.funcs:
            bodies.append(self.function(fn))
            # (nothing reads an emitted function's instructions again, nor the values its calls keep,
            # Inst.keep: its name, signature and attributes stay for the functions after it)
            if self.release_blocks:
                fn.blocks = []
            self.times.safepoint(COLLECTING)
        started = self.times.start()
        if self.callbacks or self.m.roots or self.guest_roots or self.rtdata_refs:
            own.append(self.types.of([], []))
            bodies.append([self.initializer()])
        if len(NO_NAMES) + len(NO_FIELDS) + len(NO_OPERANDS) > 0:
            raise RuntimeError("internal error: an instruction changed the lists all instructions start with")
        out = bytearray(b"\x00asm\x01\x00\x00\x00")
        section(out, 1, self.types.encode())
        imp = bytearray()
        stack = self.stack_frames or self.catches
        table = self.indirect_calls or len(self.callbacks) != 0
        uleb(imp, 3 + len(self.m.rtdatas) + len(self.import_order) + int(stack) + int(self.catches) + int(table))
        name_bytes(imp, "env")
        name_bytes(imp, "memory")
        imp.append(0x02)
        imp.append(0x00)
        uleb(imp, 1)
        name_bytes(imp, "env")
        name_bytes(imp, "data")
        imp.append(0x03)
        imp.append(I32)
        imp.append(0x00)
        name_bytes(imp, "rt")
        name_bytes(imp, "pys_recursion_state")
        imp.append(0x03)
        imp.append(I32)
        imp.append(0x00)
        if stack:
            name_bytes(imp, "rt")
            name_bytes(imp, "__stack_pointer")
            imp.append(0x03)
            imp.append(I32)
            imp.append(0x01)  # mutable global shared with the reactor
        for sym in self.m.rtdatas:
            name_bytes(imp, "rt")
            name_bytes(imp, sym)
            imp.append(0x03)
            imp.append(I32)
            imp.append(0x00)
        if self.catches:
            name_bytes(imp, "env")
            name_bytes(imp, "pystachy_exception")
            imp.append(0x04)  # tag import
            imp.append(0x00)  # exception tag
            uleb(imp, tag_type)
        if table:
            name_bytes(imp, "rt")
            name_bytes(imp, "__indirect_function_table")
            imp.extend(b"\x01\x70\x00\x01")  # a funcref table, at least one slot (zero is NULL)
        for sym in self.import_order:
            name_bytes(imp, "rt")
            name_bytes(imp, sym)
            imp.append(0x00)
            uleb(imp, self.imports[sym].typ)
        section(out, 2, imp)
        funcs = bytearray()
        uleb(funcs, len(own))
        for t in own:
            uleb(funcs, t)
        section(out, 3, funcs)
        exp = bytearray()
        uleb(exp, 1)
        name_bytes(exp, "init")
        exp.append(0x00)
        uleb(exp, self.fnindex["@main.init"])
        section(out, 7, exp)
        if self.callbacks or self.m.roots or self.guest_roots or self.rtdata_refs:
            start = bytearray()
            uleb(start, len(self.import_order) + len(self.funcs))
            section(out, 8, start)
        if self.callbacks:
            elements = bytearray([1, 1, 0])  # one passive segment of function indices
            uleb(elements, len(self.callbacks))
            for target in self.callbacks:
                uleb(elements, self.fnindex[target])
            section(out, 9, elements)
        # (the code and data sections written in place: their sizes come first, from their parts)
        size = uleb_size(len(bodies))
        for b in bodies:
            for part in b:
                size += len(part)
        out.append(10)
        uleb(out, size)
        base = len(out)  # the code section's contents, in the module
        uleb(out, len(bodies))
        starts: list[int] = []
        for b in bodies:
            starts.append(len(out) - base)
            for part in b:
                out.extend(part)
        data = bytearray()
        uleb(data, 1)
        data.append(0x00)
        data.append(0x23)
        uleb(data, 0)
        data.append(0x0B)
        uleb(data, len(self.data))
        out.append(11)
        uleb(out, len(data) + len(self.data))
        out.extend(data)
        out.extend(self.data)
        custom = bytearray()
        name_bytes(custom, "pystachy.data")
        uleb(custom, len(self.data))
        section(out, 0, custom)
        reloc = bytearray()
        name_bytes(reloc, "pystachy.reloc")
        uleb(reloc, len(self.relocs))
        for r in self.relocs:
            uleb(reloc, r)
        section(out, 0, reloc)
        if "exceptions" in attrs:
            marker = bytearray()
            name_bytes(marker, "pystachy.eh")
            section(out, 0, marker)
        lines = self.lines_section(base, starts)
        if len(lines) > 0:
            section(out, 0, lines)
        self.times.end("program.wasm.encode", started)
        return out

    def lines_section(self, base: int, starts: list[int]) -> bytearray:
        # pystachy.lines: what a traceback reads (runtime.c) of the frames its host finds, whose
        # offsets in the module are their calls'. Little-endian words: the version (1), the files
        # (a count, then each one's length, its UTF-8 and a NUL), the functions' Python names (as the
        # files), then rows sorted by offset: offset, function, file, line. A line's file index past
        # the last file names the last. Empty where no call has a line or no file is known.
        names: list[str] = []
        rows: list[int] = []   # (four words a row: as the calls come, which is by offset)
        last = -1
        ordered = True
        for j in range(len(self.funcs)):
            sites = self.sites[j]
            if len(sites) == 0:
                continue
            fn = len(names)
            names.append(self.funcs[j].pyname)
            for k in range(0, len(sites), 2):
                at = base + starts[j] + sites[k]
                line = sites[k + 1]
                if at <= last:
                    ordered = False
                last = at
                rows.append(at)
                rows.append(fn)
                rows.append(min(line // LINES, len(self.m.files) - 1))
                rows.append(line % LINES)
        if len(rows) == 0 or len(self.m.files) == 0:
            return bytearray()
        if not ordered:
            rows = sorted_rows(rows)
        out = bytearray()
        name_bytes(out, "pystachy.lines")
        word(out, 1)
        word(out, len(self.m.files))
        for f in self.m.files:
            # (a path's undecodable bytes, as Python's surrogate escapes give them back: runtime.c opens it)
            text = f.encode("utf-8", "surrogateescape")
            word(out, len(text))
            out.extend(text)
            out.append(0)
        word(out, len(names))
        for n in names:
            text = n.encode()
            word(out, len(text))
            out.extend(text)
            out.append(0)
        word(out, len(rows) // 4)
        for v in rows:
            word(out, v)
        return out


def sorted_rows(rows: list[int]) -> list[int]:
    # rows of four words, sorted as lists
    grouped = [rows[k:k + 4] for k in range(0, len(rows), 4)]
    grouped.sort()
    return [v for r in grouped for v in r]


def key_kind_operand(kind: str) -> Operand:
    digits = kind[1:] if kind.startswith("-") else kind
    if (digits.isascii() and digits.isdigit()) or kind.startswith("ptrtoint (ptr "):
        return Operand("int", kind)
    raise Refused(f"dict/set key kind {kind}")


def is_number(v: str) -> bool:
    # an int or a decimal float's text
    body = v[1:] if v.startswith("-") else v
    if body == "":
        return False
    for c in body:
        if not (c.isdigit() or c == "." or c == "e" or c == "E" or c == "+" or c == "-"):
            return False
    return body[0].isdigit()


def const_size(c: Const) -> int:
    # the bytes that lay_out_data writes for c
    if c.kind == "string":
        return rt_record_offset("Str", "", PTR) + len(c.text) + 1
    if c.kind == "tuple":
        return 8 * max(1, len(c.items))
    if c.kind == "listdata":
        return 8 * len(c.items)
    if c.kind in ("fieldnames", "callable"):
        return 4 * len(c.refs)
    if c.kind == "itab":
        return 4 * max(1, len(c.refs))
    if c.kind == "exception":
        return rt_record_offset("ExcClass", "", PTR)
    if c.kind == "classrec":
        return rt_record_offset("ReflRec", "", PTR)
    if c.kind == "classnames":
        return rt_record_offset("ReflName", "", PTR) * len(c.refs)
    if c.kind == "classfields":
        return rt_record_offset("ReflField", "", PTR) * (len(c.refs) // 2)
    if c.kind == "dynops":
        return rt_record_offset("DynOps", "", PTR)
    if c.kind == "dynrefl":
        return 2 * PTR
    if dyn_const_shape(c):
        if c.kind == "dyntype":
            return rt_record_offset("DynType", "", PTR) + PTR * max(0, len(c.refs) - 6)
        return rt_record_offset("Dyn", "", PTR)
    if c.kind == "mpz":
        return 8 + 4 * len(c.items)
    raise Refused(f"constants of kind {c.kind}")


def identity_params(fn: Func) -> None:
    # dynamic Any's identity ABI (utils.identity_abi, lowering.gen_lower): in a module with
    # dynamic values, a def also takes the identity box of each numeric parameter (%aid<j>) and,
    # where it returns a number, %idret, after its own parameters, as its calls pass them. They
    # become parameters %a<k> past its own, so that its type, locals and roots include them
    names: dict[str, str] = {}
    n = len(fn.ptypes)
    for j in range(n):
        if fn.ptypes[j] != "None" and numeric_identity(fn.ptypes[j]):
            names[f"%aid{j}"] = f"%a{len(fn.ptypes)}"
            fn.ptypes.append("dyn")
    if fn.ret != "None" and numeric_identity(fn.ret):
        names["%idret"] = f"%a{len(fn.ptypes)}"
        fn.ptypes.append("dyn")
    if not names:
        return
    for block in fn.blocks:
        for ins in block.code:
            for a in ins.args:
                if a.v in names:
                    a.v = names[a.v]


# machine IR's records, which mach.addr addresses a field of: their runtime.c records
RECORD_ELEMENTS = {"dyntype": "DynType", "classrec": "ReflRec"}

# the operations whose first operand names a slot to read or write, as a local can be
SLOT_ACCESSES = ("mem.load", "mem.store", "mach.load", "mach.store", "store", "landing")


def addressed_slots(fn: Func) -> None:
    # A slot whose address is a value (an identity ABI's &dyn result, which the callee stores
    # through) cannot be a local: it gets a word of the function's frame on the reactor's stack,
    # as a fixed tuple does, where loads, stores and the collector's stack scan reach it
    escaped: list[str] = []
    for block in fn.blocks:
        for ins in block.code:
            for k in range(len(ins.args)):
                v = ins.args[k].v
                if v in fn.slots and v not in escaped and not (k == 0 and ins.op in SLOT_ACCESSES):
                    escaped.append(v)
    for v in escaped:
        words = 2 if fn.slots[v] == BIG else 1
        del fn.slots[v]
        fn.tuple_offsets[v] = fn.frame_bytes
        fn.tuple_words[v] = words
        fn.frame_bytes += 8 * words
    # the 16 bytes where the runtime returns a promoting int (Import.sret), where any call does
    if any(ins.op == "rt" and ins.t == BIG for block in fn.blocks for ins in block.code):
        fn.tuple_offsets[SRET] = fn.frame_bytes
        fn.tuple_words[SRET] = 2
        fn.frame_bytes += 16


def dyn_const_shape(c: Const) -> bool:
    # a dynamic constant as dynamic.py makes it: a DynType (six refs, a seventh for a role; three
    # words), a box of a constant (dynbox) or of an int or float literal
    if c.kind == "dyntype":
        return len(c.refs) <= 7 and len(c.items) == 3
    if c.kind == "dynbox":
        return len(c.refs) >= 1 and len(c.items) == 0
    if c.kind in ("dynint", "dynfloat"):
        return len(c.refs) == 1 and len(c.items) == 1
    return False


def wasm_ll(wt: int, ll: str) -> str:
    # the LLVM type to push a value of LLVM type ll as, for a local of WebAssembly type wt
    if wt == I64 and ll == "i1":
        return "i64"
    return ll


def float_bytes(value: str) -> bytes:
    # Finite decimal operands and exact IEEE bits share one representation for
    # instruction immediates and constant data (including signed infinities).
    if value.startswith("bitcast (i64 ") and value.endswith(" to double)"):
        return struct.pack("<q", int(value[len("bitcast (i64 "):len(value) - len(" to double)")]))
    if value.startswith("0x"):
        return struct.pack("<Q", int(value[2:], 16))
    if is_number(value):
        return struct.pack("<d", float(value))
    raise Refused(f"a float operand {value}")


def int_cmp(o: str, unsigned: bool) -> int:
    table = UNSIGNED_CMP if unsigned else SIGNED_CMP
    if o not in table:
        raise Refused(f"comparison {o}")
    return table[o]


def float_cmp(o: str) -> int:
    # LLVM's oeq, une, olt, ole, ogt, oge (specs.FCMP) are WebAssembly's f64 comparisons
    if o not in FLOAT_CMP:
        raise Refused(f"comparison {o}")
    return FLOAT_CMP[o]


def refuse_op(i: Inst) -> int:
    raise Refused(f"{i.op} {i.operator}")


def main() -> None:
    if len(sys.argv) != 3:
        sys.stderr.write("usage: tir_wasm.py MODULE.tir OUT.wasm\n")
        sys.exit(2)
    f = open(sys.argv[1], encoding="utf-8")
    text = f.read()
    f.close()
    try:
        out = Emitter(parse(text), standard_eh(), os.getenv("WASM_GUEST_ROOTS") != "0").module()
    except Refused as e:
        sys.stderr.write(f"tir_wasm: refused: {e.what}\n")
        sys.exit(3)
    g = open(sys.argv[2], "wb")
    g.write(bytes(out))
    g.close()


if __name__ == "__main__":
    main()
