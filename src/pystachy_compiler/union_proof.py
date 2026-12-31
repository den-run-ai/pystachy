"""Finite tag and payload proofs for closed unions in typed IR.

Domains come from definitions and storage declarations, never narrowed operand metadata.
The worklist joins tag possibilities and loses equalities/conditional implications until
stable. It keeps one state per block, not a product of whole-function execution paths.
"""
from __future__ import annotations
from src.pystachy_compiler.dataflow import forward_fixpoint, live_values, truth_read
from src.pystachy_compiler.diagnostics import int_program
from src.pystachy_compiler.ir import Blk, Data, IFn, Ins, Val, owned_cell_casts, slot_register, tmpname
from src.pystachy_compiler.specs import BIG, FXBIT, RAWW, RUNTIME
from src.pystachy_compiler.symbols import ClassInfo
from src.pystachy_compiler.union_state import LiveAt, UnionState, intersect_tags, pkey, union_join, union_tags
from src.pystachy_compiler.utils import gelem, is_dict, is_gen, is_opt, is_set, is_union, is_vtuple, nullable_union_members, rt_generic, rtsig, targs, umembers, unopt


def has_length_word(t: str) -> bool:
    # The first word of runtime.c's Str (including bytes), Dict, Set and VTuple.
    return t == "str" or t == "bytes" or is_dict(t) or is_set(t) or is_vtuple(t)


def proof_number(v: str, start: int, limit: int) -> int:
    """Read exactly a canonical nonnegative ASCII integer without slicing or overflow."""
    if start >= len(v) or (v[start] == "0" and start + 1 != len(v)):
        return -1
    n = 0
    if len(v) - start <= 6:
        # Dense metadata IDs are bounded to 262144. Any six ASCII digits fit
        # safely in an integer, so check their range once instead of dividing
        # for an overflow check at every digit. Longer literals keep that check.
        for j in range(start, len(v)):
            digit = ord(v[j]) - 48
            if digit < 0 or digit > 9:
                return -1
            n = n * 10 + digit
        return n if n <= limit else -1
    for j in range(start, len(v)):
        digit = ord(v[j]) - 48
        if digit < 0 or digit > 9 or n > (limit - digit) // 10:
            return -1
        n = n * 10 + digit
    return n


def proof_slot(v: str, definitions: list[Ins | None]) -> int:
    """Match the declaration's complete slot name, separately from temporary names."""
    if not v.startswith("%"):
        return -1
    dot = v.rfind(".")
    if dot < 1:
        return -1
    n = proof_number(v, dot + 1, len(definitions) - 1)
    if n < 0:
        return -1
    i = definitions[n]
    if i is None or i.op != "slot":
        return -1
    name = i.s if i.s != "" else "h"
    if dot != len(name) + 1:
        return -1
    for j in range(len(name)):
        if v[j + 1] != name[j]:
            return -1
    return n


def proof_origin(v: str, fn: IFn, definitions: list[Ins | None], origins: list[int]) -> int:
    if v.startswith("%a"):
        n = proof_number(v, 2, len(fn.f.ptypes) - 1)
        return n if n >= 0 and is_union(fn.f.ptypes[n]) else -1
    if v.startswith("%t"):
        n = proof_number(v, 2, len(definitions) - 1)
        if n >= 0:
            i = definitions[n]
            if i is not None and i.op == "mem.load":
                return origins[n]
    return -1


def simple_union_proof(fn: IFn, utags: dict[str, int], at: dict[str, int] | None = None, successors: list[list[str]] | None = None, types: dict[str, list[str]] | None = None, classes: dict[str, ClassInfo] | None = None) -> bool:
    """Certify immutable parameter narrowing without allocating dataflow states.

    This is a sufficient proof, never a rejection rule. Unrecognized sources, mutable
    storage, nullable values, raw transport and nonlocal control-flow proofs use the
    general solver. No fact comes from an operand's narrowed type annotation.
    """
    domains: dict[str, list[str]] = {} if types is None else types
    class_types: dict[str, ClassInfo] = {} if classes is None else classes
    found = False
    for t in fn.f.ptypes:
        if is_union(t):
            ts = domains[t] if t in domains else umembers(t)
            if nullable_union_members(ts, class_types):
                return False
            for member in ts:
                if member == "" or member == "None" or is_opt(member) or is_union(member):
                    return False
            # This cache is local to this proof/verification call; it is never reused
            # to skip shape validation of another function or a changed instruction.
            domains[t] = ts
            found = True
    if not found:
        return False
    size = len(fn.slots) + len(fn.blocks) + 1
    for b in fn.blocks:
        size += len(b.code)
    # IFn.n also numbers labels and slots. Bound both absolute space and sparsity
    # before allocating: malformed or unusually sparse functions use the solver.
    if fn.n < 0 or fn.n > 262144 or fn.n > size * 8:
        return False
    definitions: list[Ins | None] = [None] * (fn.n + 1)
    origins: list[int] = [-1] * (fn.n + 1)
    for i in fn.slots:
        n = i.r[0]
        if n < 0 or n > fn.n or definitions[n] is not None:
            return False
        definitions[n] = i
        # -2 is an uninitialized union slot; -1 means unusable or unknown.
        if is_union(i.t):
            origins[n] = -2
    predecessors: list[int] = [-1] * len(fn.blocks)
    blocks = {fn.blocks[n].label: n for n in range(len(fn.blocks))} if at is None else at
    # Collect every definition and inspect all slot writes/escapes before deriving
    # any load alias. A late overwrite or escape must invalidate earlier loads too.
    for bn in range(len(fn.blocks)):
        b = fn.blocks[bn]
        if b.handler != "" or len(b.code) == 0:
            return False
        for i in b.code:
            if i.op == "union.raw" or (i.op == "rt" and (i.s == "ubox" or i.s == "ubox_opt")):
                return False
            for n in i.r:
                if n < 0 or n > fn.n or definitions[n] is not None:
                    return False
                definitions[n] = i
            for j in range(len(i.a)):
                n = proof_slot(i.a[j].v, definitions)
                if n >= 0 and origins[n] != -1:
                    if j != 0 or (i.op != "mem.load" and i.op != "mem.store"):
                        origins[n] = -1
                    elif i.op == "mem.load" and b.label == "entry" and origins[n] == -2:
                        origins[n] = -1
                    elif i.op == "mem.store":
                        source = i.a[1].v
                        p = proof_number(source, 2, len(fn.f.ptypes) - 1) if source.startswith("%a") else -1
                        if b.label == "entry" and origins[n] == -2 and p >= 0 and is_union(fn.f.ptypes[p]):
                            origins[n] = p
                        else:
                            origins[n] = -1
        targets = list(b.code[-1].b) if successors is None else successors[bn]
        if successors is None:
            last = b.code[-1]
            if last.op == "check":
                ck = last.x if last.x != "" else last.s
                if ck in fn.cold:
                    targets.append(fn.cold[ck])
        for target in targets:
            if target == "entry" or target not in blocks:
                return False
            n = blocks[target]
            predecessors[n] = bn if predecessors[n] == -1 else -2
    guards: list[int] = [-1] * len(fn.blocks)
    for bn in range(len(fn.blocks)):
        b = fn.blocks[bn]
        branch = b.code[-1]
        tag = -1
        origin = -1
        for i in b.code:
            for a in i.a:
                n = proof_number(a.v, 2, fn.n) if a.v.startswith("%t") else -1
                producer = definitions[n] if n >= 0 else None
                if producer is not None and producer.op == "union.payload":
                    # Definitions are complete before checking any consumer, even
                    # a use textually before its producer or in an earlier block.
                    if n == producer.r[0]:
                        return False
                    if i.op == "phi" or i.op == "select" or i.op == "slot.pack" or i.op == "mem.store" or i.op == "mach.store" or i.op == "rt":
                        return False
                    t = i.t if i.op == "slot.unpack" else a.t
                    if t != producer.s:
                        return False
            if i.op == "mem.load" and is_union(i.t):
                n = proof_slot(i.a[0].v, definitions)
                if n >= 0 and origins[n] >= 0:
                    origins[i.r[0]] = origins[n]
            if i.op == "union.tag" or (i.op == "mach.load" and i.t == "int"):
                origin = proof_origin(i.a[0].v, fn, definitions, origins)
                if origin < 0:
                    return False
                tag = i.r[0]
            if (i.op == "num.cmp" or i.op == "scalar.cmp") and (i.s == "==" or i.s == "!=" or i.s == "eq" or i.s == "ne") and i.a[0].t == "int" and i.a[1].t == "int" and branch.op == "cbr" and branch.a[0].v.startswith("%t") and proof_number(branch.a[0].v, 2, fn.n) == i.r[0]:
                x = i.a[0].v
                y = i.a[1].v
                if y.startswith("%t") and proof_number(y, 2, fn.n) == tag:
                    x = y
                if x.startswith("%t") and proof_number(x, 2, fn.n) == tag and origin >= 0:
                    guards[bn] = i.r[0]
                    origins[i.r[0]] = origin
    for bn in range(len(fn.blocks)):
        for i in fn.blocks[bn].code:
            if i.op != "union.payload":
                continue
            origin = proof_origin(i.a[0].v, fn, definitions, origins)
            if origin < 0:
                return False
            domain = domains[fn.f.ptypes[origin]]
            possible = domain
            proven = possible[0] if len(possible) == 1 else ""
            node = bn
            # Bound this local search independently of function size. Longer proofs
            # use the general worklist rather than multiplying backward walks.
            steps = 0
            while proven == "" and len(possible) > 1 and predecessors[node] >= 0 and steps < 8:
                parent = predecessors[node]
                guard = guards[parent]
                if guard >= 0 and origins[guard] == origin:
                    cmp = definitions[guard]
                    if cmp is None:
                        return False
                    literal = cmp.a[1].v if cmp.a[0].v.startswith("%t") else cmp.a[0].v
                    value = proof_number(literal, 0, 9223372036854775807)
                    member = ""
                    for t in domain:
                        if value >= 0 and t in utags and utags[t] == value:
                            member = t
                    if member != "":
                        branch = fn.blocks[parent].code[-1]
                        yes = (fn.blocks[node].label == branch.b[0]) == (cmp.s == "==" or cmp.s == "eq")
                        if len(possible) == 2 and possible[0] != possible[1] and member in possible:
                            proven = member if yes else possible[1] if possible[0] == member else possible[0]
                        else:
                            possible = [t for t in possible if (t == member) == yes]
                            if len(possible) == 1:
                                proven = possible[0]
                node = parent
                steps += 1
            if proven == "" or proven != i.s:
                return False
    return True



def private_optional_reads(fn: IFn, narrowed: dict[str, dict[str, bool]], at: dict[str, int], successors: list[list[str]]) -> bool:
    """Prove loads from private local slots with nonnull facts on every incoming edge.

    This certificate only accepts reads of SSA values whose own load already had
    a nonnull slot. Unfamiliar origins, control flow or bounds use UnionProof.

    Each slot has a number, and a block's facts are the slots known to hold no None: a bit
    for each, 32 to a word, in words of the block's own. (One int held them once, and so 62
    slots at most: a function with a 63rd local that may be None went to UnionProof, whose
    time and memory then grew with the square of a loop's locals, #2264.)
    """
    if fn.n < 0 or fn.n > 262144 or len(fn.blocks) == 0:
        return False
    seen = [False] * (fn.n + 1)
    loads: dict[str, str] = {}
    origin: dict[str, int] = {}
    locals_: dict[str, bool] = {}
    for i in fn.slots:
        n = i.r[0]
        name = slot_register(i)
        if n < 0 or n > fn.n or name in locals_:
            return False
        seen[n] = True
        locals_[name] = i.k == 0 and is_opt(i.t)
    slots: dict[str, int] = {}
    for k in range(len(fn.blocks)):
        for i in fn.blocks[k].code:
            for n in i.r:
                if n < 0 or n > fn.n or seen[n]:
                    return False
                seen[n] = True
                v = tmpname(n)
                if v in narrowed:
                    if i.op != "mem.load" or not locals_.get(i.a[0].v, False):
                        return False
                    slot = i.a[0].v
                    if slot not in slots:
                        slots[slot] = len(slots)
                    loads[v] = slot
                    origin[v] = k
    if len(loads) != len(narrowed):
        return False
    # An operand outside its load's block is accepted only along an unambiguous
    # chain from that load. Count handler edges even before EH lowering.
    pred = [-1] * len(fn.blocks)
    incoming_edges = [0] * len(fn.blocks)
    for k in range(len(fn.blocks)):
        last = fn.blocks[k].code[-1]
        targets = successors[k]
        if last.op == "cbr":
            if len(last.b) != 2 or last.b[0] == last.b[1] or targets != last.b:
                return False
        elif last.op == "check":
            cold = fn.cold.get(last.x if last.x != "" else last.s, "")
            if len(last.b) != 1 or cold == "" or last.b[0] == cold or len(targets) != 2 or targets[0] != last.b[0] or targets[1] != cold:
                return False
        for label in targets:
            if label not in at:
                return False
            dest = at[label]
            pred[dest] = k if pred[dest] == -1 else -2
            incoming_edges[dest] += 1
        handler = fn.blocks[k].handler
        if handler != "":
            if handler not in at:
                return False
            pred[at[handler]] = -2
            incoming_edges[at[handler]] += 1
    edges: list[list[int]] = []
    guards: list[int] = []
    orders: list[bool] = []
    # (each block's steps, in order: (-1, slot) reads a value loaded from the slot where it is
    # known to hold no None; (slot, source) stores into the slot what was loaded from source,
    # -1 for any other value. Its guard is the slot that its branch tests, -1 for none)
    steps: list[list[tuple[int, int]]] = []
    # (the blocks whose facts are known so far: the entry block and each landing block, which
    # start with none)
    pending = [False] * len(fn.blocks)
    pending[0] = True
    # (each block's loaded values and their slots, and its definitions of narrowed values:
    # one table of each, emptied for each block, #1644)
    current: dict[str, int] = {}
    localdefs: dict[str, bool] = {}
    for k in range(len(fn.blocks)):
        b = fn.blocks[k]
        if b.handler != "":
            pending[at[b.handler]] = True
        last = b.code[-1]
        branch = last.a[0].v if last.op == "cbr" or last.op == "check" else ""
        if len(current) > 0:
            current.clear()
        if len(localdefs) > 0:
            localdefs.clear()
        ops: list[tuple[int, int]] = []
        guard = -1
        first = False
        for i in b.code:
            for j in range(len(i.a)):
                a = i.a[j]
                if a.v in slots and (j != 0 or (i.op != "mem.load" and i.op != "mem.store")):
                    return False
                if a.v in narrowed and a.t in narrowed[a.v]:
                    if i.op == "phi":
                        return False
                    p = k
                    for depth in range(16):
                        if p == origin[a.v] or p < 0:
                            break
                        p = pred[p]
                    if p != origin[a.v] or (p == k and a.v not in localdefs):
                        return False
            if i.op == "mem.load" and i.a[0].v in slots:
                v = tmpname(i.r[0])
                slot = slots[i.a[0].v]
                current[v] = slot
                if v in narrowed:
                    localdefs[v] = True
                    ops.append((-1, slot))
            elif i.op == "mem.store" and i.a[0].v in slots:
                slot = slots[i.a[0].v]
                ops.append((slot, current.get(i.a[1].v, -1)))
                if slot == guard:
                    guard = -1
                for old in list(current):
                    if current[old] == slot:
                        del current[old]
            elif i.op == "ptr.cmp" and (i.s == "==" or i.s == "!=") and tmpname(i.r[0]) == branch:
                if i.a[0].v == "null" or i.a[1].v == "null":
                    guard = current.get(i.a[0].v if i.a[1].v == "null" else i.a[1].v, -1)
                    first = (i.s == "!=") == (last.op == "cbr")
        out: list[int] = []
        for j in range(len(successors[k])):
            label = successors[k][j]
            if last.op == "cbr" and ((branch == "true" and j == 1) or (branch == "false" and j == 0)):
                continue
            d = at[label]
            destblock = fn.blocks[d]
            # Short-circuit "and"/"or" branches through a Boolean phi. On the
            # incoming condition's own edge the phi result is already known.
            if len(destblock.code) == 2 and destblock.code[0].op == "phi" and destblock.code[1].op == "cbr":
                phi = destblock.code[0]
                destbr = destblock.code[1]
                if phi.t == "bool" and tmpname(phi.r[0]) == destbr.a[0].v:
                    if len(phi.a) != 2 or len(phi.b) != 2 or incoming_edges[d] != 2:
                        return False
                    for parent in phi.b:
                        if phi.b.count(parent) != 1 or parent not in at or label not in successors[at[parent]]:
                            return False
                    if b.label not in phi.b:
                        return False
                    incoming = phi.a[phi.b.index(b.label)].v
                    if incoming == "true" or incoming == "false":
                        d = at[destbr.b[0 if incoming == "true" else 1]]
                    elif last.op == "cbr" and incoming == branch and last.b[0] != last.b[1]:
                        d = at[destbr.b[j]]
            out.append(d)
        edges.append(out)
        guards.append(guard)
        orders.append(first)
        steps.append(ops)
    # Facts only shrink, as each edge into a block leaves those every edge so far brought, so
    # a read that fails with a block's facts so far fails with its final ones, and the answer
    # does not depend on the order of the visits. The pending block that comes first in the
    # function is visited next: most blocks come after those that branch to them, which have
    # then all brought their facts, where the last block reached was visited first and again
    # for each later edge with fewer facts, as were the blocks after it. A function that still
    # needs more visits than the single int's 62 slots allowed each block goes to UnionProof.
    width = (len(slots) + 31) >> 5
    starts = [0] * (len(fn.blocks) * width)
    reached = [pending[k] for k in range(len(pending))]
    facts = [0] * width
    budget = 64 * len(fn.blocks)
    low = 0
    while True:
        while low < len(pending) and not pending[low]:
            low += 1
        if low == len(pending):
            return True
        k = low
        pending[k] = False
        budget -= 1
        if budget < 0:
            return False
        for w in range(width):
            facts[w] = starts[k * width + w]
        for action in steps[k]:
            slot = action[0]
            source = action[1]
            known = source >= 0 and (facts[source >> 5] >> (source & 31)) & 1 != 0
            if slot < 0:
                if not known:
                    return False
            elif known:
                facts[slot >> 5] |= 1 << (slot & 31)
            else:
                facts[slot >> 5] &= ~(1 << (slot & 31))
        for j in range(len(edges[k])):
            d = edges[k][j]
            guard = guards[k] if (j == 0) == orders[k] else -1
            changed = not reached[d]
            for w in range(width):
                give = facts[w]
                if guard >= 0 and guard >> 5 == w:
                    give |= 1 << (guard & 31)
                joined = give if not reached[d] else starts[d * width + w] & give
                if starts[d * width + w] != joined:
                    starts[d * width + w] = joined
                    changed = True
            if changed:
                reached[d] = True
                pending[d] = True
                if d < low:
                    low = d


class UnionProof:
    def __init__(self, fn: IFn, utags: dict[str, int], calls: dict[str, dict[str, dict[str, int]]] | None = None, globals: dict[str, str] | None = None, declarations: list[Val] | None = None, consts: dict[str, Data] | None = None, narrowed: dict[str, dict[str, bool]] | None = None, kin: dict[str, dict[str, bool]] | None = None, unions: bool = True, classes: dict[str, ClassInfo] | None = None, ureads: dict[str, dict[str, bool]] | None = None, live: dict[str, LiveAt] | None = None, blocks: dict[str, int] | None = None):
        self.fn = fn
        self.classes: dict[str, ClassInfo] = {} if classes is None else classes
        # (the effects of each call op of fn, by its op, s and x, where they are known
        # (call_effects): whether it writes or raises, and the storage classes it writes, its wL
        # wD wO and wG bits: a call that writes no global keeps the facts of globals' storage,
        # and one that writes no object those of the fields that field keys name, field_key)
        self.calls: dict[str, dict[str, dict[str, int]]] = {} if calls is None else calls
        # (for the class of each object whose field fn addresses, those that may be the same
        # object, ircheck's kin; and the class of each field key's object)
        self.kin: dict[str, dict[str, bool]] = {} if kin is None else kin
        self.keyclass: dict[str, str] = {}
        self.keys_by_owner: dict[str, list[str]] = {}
        self.fieldobjs: dict[str, bool] = {}
        # (the values that operands read at a type without None, which their definitions give as
        # opt[U], by the types they read them at: ircheck.optional_reads; and the blocks whose
        # edges carry such a read of a phi's)
        self.narrowed: dict[str, dict[str, bool]] = {} if narrowed is None else narrowed
        # (the values of a closed union that operands read at a union without some member of
        # theirs, by those types: ircheck.union_reads, whose boxes must hold its members alone)
        self.ureads: dict[str, dict[str, bool]] = {} if ureads is None else ureads
        self.phireads: dict[str, bool] = {}
        self.tags: dict[str, str] = {}
        self.full: list[str] = ["?", "None"]
        for t in utags:
            self.tags[str(utags[t])] = t
            if t not in self.full:
                self.full.append(t)
        self.full.sort()
        self.base: dict[str, list[str]] = {}
        # Finalized domains are immutable, as in UnionState. Many declarations
        # have the same type; share its domain only within this proof invocation.
        self.domains: dict[str, list[str]] = {}
        self.native: dict[str, str] = {}
        self.sigs: dict[str, list[str]] = {}  # (runtime_type: each runtime function's signature, rtsig)
        self.memtypes: dict[str, str] = {}
        self.declaredtypes: dict[str, str] = {}  # (declared(), by value)
        self.defs: dict[str, Ins] = {}
        # (each label's block's position: gen_verify's, where it gives it, #1644)
        self.blocks: dict[str, int] = {} if blocks is None else blocks
        self.raw: dict[str, bool] = {}
        self.rawslots: dict[str, bool] = {}
        self.bitsneeded: dict[str, bool] = {}
        self.bitsslots: dict[str, bool] = {}
        self.tagvals: dict[str, bool] = {}
        self.tagslots: dict[str, bool] = {}
        self.private: dict[str, bool] = {}
        # (the slots that only loads and stores name, machine ones too, as a loop's index is read
        # and stored: no other address names such a slot, so a store to it changes no other
        # storage. And the cells of variables that closures take, Gen.cells: an address that a
        # cast makes of a word loaded from the function's environment and that only loads and
        # stores use, or a store takes as its value: the environment of a function nested
        # deeper holds the cell's address. The variable's function and its nested functions
        # store a cell, through an address that gives each of them every raw write effect
        # (Gen.opfx: RAWW), so a call whose effects are known and have no write of an object,
        # wO, stores none: killmem. The word itself may go nowhere else but into a store as its
        # value and into a call of compiled code: a runtime entry's effects name no write
        # through a raw address, memcpy's.
        # Neither in a generator: where it suspends, the variable's function may store the
        # cell, and no rule here forgets a fact at a yield (#2276), so its facts keep the
        # earlier, wider rule, which forgets them at the loop or the call that such code has)
        self.direct: dict[str, bool] = {}
        self.cells: dict[str, bool] = {}
        # (and every slot of the function, escaped or not: its frame's memory, which no cell, field
        # or global is, so a store to it changes none of theirs. A call passes one as the buffer
        # of its result's identity box, which the callee's store there, wB, changes: ircheck's
        # identity_buffer_error)
        self.ownslots: dict[str, bool] = {}
        suspends = False
        self.roots: dict[str, str] = {}
        self.addresses: dict[str, bool] = {}
        self.bad: list[str] = []
        self.badblocks: list[str] = []
        self.visits = 0
        wanted: dict[str, bool] = {}
        # Storage facts can be read only at addresses named by this function.
        # Include every block, even unreachable ones and later phi operands.
        # Keep named globals separate so unused names need no prefixed strings.
        references: dict[str, bool] = {}
        named: dict[str, bool] = {}
        for b in fn.blocks:
            for i in b.code:
                if i.op == "field.addr" and len(self.narrowed) > 0:
                    self.fieldobjs[i.a[0].v] = True
                for a in i.a:
                    references[a.v] = True
                    if a.v.startswith("@g."):
                        named[a.v[3:]] = True
        if globals is not None:
            for v in globals:
                if v in named:
                    self.typebase("MU:@g." + v, globals[v])
                    self.memtypes["@g." + v] = globals[v]
                else:
                    self.type_domain(globals[v])
        if declarations is not None:
            # Hidden defaults and class storage have the same declared native types
            # as named globals. A call can change their values, not their layouts.
            for declaration in declarations:
                if declaration.v in references:
                    self.typebase(pkey("MU:", declaration.v), declaration.t)
                    self.memtypes[declaration.v] = declaration.t
                else:
                    self.type_domain(declaration.t)
        for n in range(len(fn.f.ptypes)):
            t = fn.f.ptypes[n]
            v = "%a" + str(n)
            self.native[v] = t
            # (an address &T, or a packed slot *T, which this proof has always treated alike)
            if t.startswith("&") or t.startswith("*"):
                self.memtypes[v] = t[1:]
            self.typebase(("MU:" if t.startswith("&") or t.startswith("*") else "U:") + v, t[1:] if t.startswith("&") or t.startswith("*") else t)
        for i in fn.slots:
            if i.k == 2:
                # (a stack tuple's register is a tuple value, not storage that is loaded; its
                # type still joins the fallback universe, as an unreferenced declaration's does)
                self.type_domain(i.t)
                continue
            # (a local's "is assigned" flag shares its number: named by number alone, its bool
            # would replace the local's storage type)
            v = slot_register(i)
            self.private[v] = True
            self.ownslots[v] = True
            self.direct[v] = True
            self.roots[v] = v
            self.memtypes[v] = i.t
            self.typebase(pkey("MU:", v), i.t)
        # (the int words that a slot.unpack reads as a slot of another type: an int's domain, int,
        # would say it holds a box of a union's int member, where it holds no box that a type says:
        # its domain is "%int", a machine word's, of no union, until memory's facts that a type
        # declares give it theirs, as a generator promise's first word's do, #2280)
        unpacked: dict[str, bool] = {}
        for b in fn.blocks:
            for i in b.code:
                if i.op == "slot.unpack" and len(i.a) == 1 and i.t != "int":
                    unpacked[i.a[0].v] = True
        for bn in range(len(fn.blocks)):
            b = fn.blocks[bn]
            if blocks is None:
                self.blocks[b.label] = bn
            for i in b.code:
                for number in i.r:
                    v = tmpname(number)
                    self.defs[v] = i
                    self.native[v] = i.t
                if i.op == "ovf":
                    self.native[tmpname(i.r[1])] = "int"
                    self.native[tmpname(i.r[2])] = "bool"
                if (i.op == "tuple.load" or i.op == "dyn.payload"):
                    # Their element/member contracts are checked by their own typed
                    # operations; closed-union proof tracking starts at union reads.
                    self.native[tmpname(i.r[-1])] = i.s
                if i.op == "alloc.fixed" or (i.op == "rt" and (i.s == "alloc" or i.s == "alloc_atomic")):
                    v = tmpname(i.r[0])
                    self.roots[v] = v
                for a in i.a:
                    if consts is not None and a.v in consts:
                        # A constant tuple (Gen.tuple_const) is immutable storage of its own
                        # fixed tuple type (its Data's text), as an alloc.fixed's tuple is once
                        # its slots are stored; an indexed read may see it as a machine pointer.
                        self.roots[a.v] = a.v
                        self.native[a.v] = consts[a.v].text
                if len(i.r) == 1:
                    # (an address, or the packed slot of a list read or a runtime call; a packed
                    # slot that another op makes is a value, as its %slot type made it)
                    held = i.t.startswith("&") or (i.t.startswith("*") and (i.op == "list.load" or i.op == "rt"))
                    if not held and i.t == "int" and tmpname(i.r[0]) in unpacked:
                        self.base[pkey("U:", tmpname(i.r[0]))] = ["%int"]
                    else:
                        self.typebase(pkey("MU:" if held else "U:", tmpname(i.r[0])), i.t[1:] if held else i.t)
                    if held and i.op != "rt":
                        self.memtypes[tmpname(i.r[0])] = i.t[1:]
                for j in range(len(i.a)):
                    v = i.a[j].v
                    if v in self.private and (j != 0 or (i.op != "mem.load" and i.op != "mem.store")):
                        del self.private[v]
                    if v in self.direct and (j != 0 or (i.op != "mem.load" and i.op != "mem.store" and i.op != "mach.load" and i.op != "mach.store")):
                        del self.direct[v]
                if i.op == "cast" and i.s == "bits" and len(i.r) == 1 and len(i.a) == 1 and i.a[0].t == "%ptr" and i.t.startswith("&"):
                    self.cells[tmpname(i.r[0])] = True
                if i.op.startswith("gen.") and i.op != "gen.resume":
                    suspends = True
                if (i.op == "union.tag" or i.op == "union.payload" or i.op == "union.raw"):
                    wanted[pkey("U:", i.a[0].v)] = True
                    if i.op == "union.tag":
                        self.tagvals[tmpname(i.r[0])] = True
                    else:
                        self.raw[tmpname(i.r[1])] = True
                        self.bitsneeded[tmpname(i.r[1])] = True
                        self.addresses[tmpname(i.r[0])] = True
                if i.op == "ptr.cmp":
                    for a in i.a:
                        # (without union obligations only a test of what may be None matters:
                        # an optional value's, whose read may lean on it)
                        if unions or is_opt(a.t) or is_union(a.t):
                            wanted[pkey("U:", a.v)] = True
                if i.op == "scalar.cmp" and (i.s == "eq" or i.s == "ne") and i.a[0].t == "%ptr" and (i.a[0].v == "null" or i.a[1].v == "null"):
                    for a in i.a:
                        wanted[pkey("U:", a.v)] = True  # (a test of a pointer word against null: a None test)
                if i.op == "rt" and (i.s == "ubox" or i.s == "ubox_opt"):
                    wanted[pkey("U:", tmpname(i.r[0]))] = True
                    if i.a[0].v.startswith("%"):
                        self.tagvals[i.a[0].v] = True
                    if i.s == "ubox" and i.a[1].v.startswith("%"):
                        self.bitsneeded[i.a[1].v] = True
        # (in a generator, the cells whose facts its suspension keeps, as it did before it forgot
        # anything there: the frontend tests a closure's cell again after a yield where the
        # function that owns it may bind it again, specs.py's STALE; its other rules forget them)
        self.yieldcells: dict[str, bool] = {}
        if suspends:
            for v in self.cells:
                if v in self.defs and self.env_word(self.defs[v].a[0].v):
                    self.yieldcells[v] = True
            self.direct = {}
            self.cells = {}
        for v in list(self.cells):
            if not self.env_word(self.defs[v].a[0].v):
                del self.cells[v]
        # (of those, the cells that no call this function makes stores: IFn.ownedcells)
        self.calm: dict[str, bool] = {}
        owned = owned_cell_casts(fn)
        if len(self.cells) > 0:
            words: dict[str, bool] = {}
            for v in self.cells:
                words[self.defs[v].a[0].v] = True
            for b in fn.blocks:
                for i in b.code:
                    for j in range(len(i.a)):
                        v = i.a[j].v
                        if v in self.cells and (i.op != "mem.store" and (j != 0 or i.op != "mem.load") and (j == 0 or i.op != "mach.store")):
                            del self.cells[v]
                        elif v in words and i.op != "cast" and i.op != "call" and i.op != "icall" and i.op != "init":
                            if j == 0 or (i.op != "mem.store" and i.op != "mach.store"):
                                words[v] = False
            # (each cast of a cell's word must be such an address: another one's uses are not
            # the cell's to answer for)
            for b in fn.blocks:
                for i in b.code:
                    if i.op == "cast" and len(i.a) == 1 and i.a[0].v in words and (len(i.r) != 1 or tmpname(i.r[0]) not in self.cells):
                        words[i.a[0].v] = False
            for v in list(self.cells):
                if not words[self.defs[v].a[0].v]:
                    del self.cells[v]
        for v in self.cells:
            if v in owned:
                self.calm[v] = True
        for b in fn.blocks:
            for i in b.code:
                if (i.op == "rt" and len(i.r) == 1) or i.op == "list.load":
                    self.native[tmpname(i.r[0])] = self.runtime_type(i, i.t, 0)
                if i.op == "rt" and i.s == "vtuple.get" and len(i.r) == 1 and len(i.a) == 2:
                    # A tuple[U, ...]'s item at an index, which pys_vtuple_get checks against its
                    # length: a box of that union, as an item slot's (below) or a list's (list.get)
                    owner = self.declared(i.a[0].v)
                    owner = owner[4:-1] if is_opt(owner) else owner
                    item = targs(owner)[0] if owner.startswith("vtuple[") else ""
                    if is_union(item[4:-1] if is_opt(item) else item):
                        self.typebase(pkey("U:", tmpname(i.r[0])), item)
                if i.op == "mach.addr" and len(i.r) == 1 and len(i.a) == 2:
                    # An item slot of a tuple whose items are all of one union type (a fixed
                    # tuple's, or a tuple[U, ...]'s past its header) holds a box of that union:
                    # container typing is its own contract, as for a list's items (list.get), so
                    # an item read from the slot has its members. A length read is no union read.
                    # (Also of a tuple that may be None, read where it is not: a field's.)
                    owner = self.declared(i.a[0].v)
                    owner = owner[4:-1] if is_opt(owner) else owner
                    items = targs(owner) if owner.startswith("tuple[") or owner.startswith("vtuple[") else []
                    if len(items) > 0 and all(x == items[0] for x in items) and is_union(items[0][4:-1] if is_opt(items[0]) else items[0]) and self.item_slot(i, owner.startswith("vtuple["), len(items)):
                        self.typebase(pkey("MU:", tmpname(i.r[0])), items[0])
                if i.op == "gen.promise" and len(i.r) == 1 and len(i.a) == 1 and i.a[0].t.startswith("gen["):
                    # The first word of a generator's promise (GENVAL) holds the value it yielded
                    # last, which its yield stores and the code that resumed it reads (gen_value):
                    # where its yield type is a union, a box of that union. Generator typing is its
                    # own contract, as a container's is for its items, so a value read from that
                    # word has the union's members (#2280); a read of another word (its state, its
                    # send slot) is at an address that mach.addr makes of the promise, no union read
                    item = targs(i.a[0].t)[0]
                    if is_union(item[4:-1] if is_opt(item) else item):
                        self.typebase(pkey("MU:", tmpname(i.r[0])), item)
        # Backward relevance for boxed values and forward/backward transport closure for
        # tags and bits. Literals never become tainted: the same integer spelling in an
        # unrelated loop index does not make that index a payload.
        # (unions: fn has closed-union obligations, whose boxes each have more than one member;
        # without them the proof runs for reads of optional values alone, which need only their
        # own values, what tests compare and what those are loaded from, below)
        for k in self.base:
            if unions and len(self.base[k]) > 1:
                wanted[k] = True
        for v in self.narrowed:
            wanted[pkey("U:", v)] = True
        for v in self.ureads:
            wanted[pkey("U:", v)] = True
        if len(self.narrowed) > 0:
            # (an object whose optional field a field key names, and the slot it is loaded from:
            # a narrowed read of the field may lean on a test of an earlier read of it)
            for b in fn.blocks:
                for i in b.code:
                    if i.op == "field.addr" and i.a[0].v.startswith("%") and is_opt(i.t[1:]):
                        wanted[pkey("U:", i.a[0].v)] = True
                        if pkey("U:", i.a[0].v) not in self.base:
                            self.typebase(pkey("U:", i.a[0].v), self.native.get(i.a[0].v, ""))
        for b in fn.blocks:
            for i in b.code:
                if i.op != "phi":
                    break
                for j in range(len(i.a)):
                    if (i.a[j].v in self.narrowed and i.a[j].t in self.narrowed[i.a[j].v]) or (i.a[j].v in self.ureads and i.a[j].t in self.ureads[i.a[j].v]):
                        self.phireads[i.b[j]] = True
        if len(self.raw) > 0:
            self.tag_slots(fn)
        changed = True
        while changed:
            before = len(wanted) + len(self.raw) + len(self.rawslots) + len(self.bitsneeded) + len(self.bitsslots) + len(self.tagvals) + len(self.tagslots) + len(self.roots)
            for b in fn.blocks:
                for i in b.code:
                    r = tmpname(i.r[0]) if len(i.r) > 0 else ""
                    if (i.op == "mach.addr" or i.op == "field.addr" or (i.op == "cast" and i.t.startswith("&"))) and i.a[0].v in self.roots:
                        self.roots[r] = self.roots[i.a[0].v]  # (a cast's address is its operand's: lowering erases it)
                    if pkey("U:", r) in wanted:
                        if (i.op == "phi" or i.op == "slot.pack" or i.op == "slot.unpack" or i.op == "cast"):
                            for a in i.a:
                                wanted[pkey("U:", a.v)] = True
                        if i.op == "select":
                            for a in i.a[1:]:
                                wanted[pkey("U:", a.v)] = True
                        if (i.op == "mem.load" or i.op == "mach.load"):
                            wanted[pkey("MU:", i.a[0].v)] = True
                    if (i.op == "mem.store" or i.op == "mach.store") and pkey("MU:", i.a[0].v) in wanted:
                        wanted[pkey("U:", i.a[1].v)] = True
                    if i.op == "mach.load" and i.t == "int" and pkey("U:", i.a[0].v) in wanted and not self.length_read(i.a[0].v):
                        self.tagvals[r] = True
                    self.transport_closure(i, self.raw, self.rawslots, True)
                    if i.op != "slot.pack":
                        self.transport_closure(i, self.bitsneeded, self.bitsslots, False)
                    self.transport_closure(i, self.tagvals, self.tagslots, False)
            for v in self.raw:
                self.bitsneeded[v] = True
            for v in self.rawslots:
                self.bitsslots[v] = True
            changed = before != len(wanted) + len(self.raw) + len(self.rawslots) + len(self.bitsneeded) + len(self.bitsslots) + len(self.tagvals) + len(self.tagslots) + len(self.roots)
        for k in list(self.base):
            if k not in wanted:
                del self.base[k]
        for v in self.bitsslots:
            if v not in self.memtypes and v in self.roots:
                owner = self.native.get(self.roots[v], "")
                if owner.startswith("tuple["):
                    elements = targs(owner)
                    if len(elements) > 0 and all(t == elements[0] for t in elements):
                        # A homogeneous fixed tuple keeps one native element contract
                        # after its element load is lowered to an indexed machine load.
                        self.memtypes[v] = elements[0]
            if v in self.memtypes:
                self.base["MB:" + v] = [self.memtypes[v]]
        # Facts matter only while their value or storage address can still be read.
        # Retaining completed selectors at every later join multiplies unrelated work.
        # (gen_verify gives each proof of a function the same liveness, #1644)
        self.livevalues: dict[str, LiveAt] = live_values(fn, self.blocks) if live is None else live

    def tag_slots(self, fn: IFn) -> None:
        # The tag half of a union local that unionslots split holds a tag that only tests read
        # where its box never leaves the local: no ubox names its loads, which is what makes a
        # slot's loads tags above. A payload that the local was given from another union, an int
        # that isinstance() narrowed stored into an int | float local, is then read after a test
        # that no fact connects to it. So the loads of such a slot are tags too, by what the
        # function does with it alone: a slot of ints that only its loads and stores name
        # (private), where every value stored is a tag, a member's number (self.tags), the
        # result of a union.tag, a load of such a slot or a phi of such values, and every use of
        # its loads, and of those phis, is a test for equality with a member's number, a
        # switch, a ubox's tag, a store into such a slot or such a phi. A tag fact says what
        # number a value is, which is true of any int; what the rule keeps out is a value that
        # may be no member's number, which a test against a number that is none would take for
        # one (compare drops "?" where they differ), and the closure below from reaching ints
        # that are no tags through a phi or a slot they share with one. The flag of a split
        # int | None holds 0, no member's number, and is tested against it: it is no tag.
        slots: dict[str, bool] = {}
        for v in self.private:
            if self.memtypes.get(v, "") == "int":
                slots[v] = True
        if len(slots) == 0:
            return
        loads: dict[str, str] = {}  # a load of such a slot -> the slot
        needs: dict[str, list[str]] = {}  # a slot or an int phi -> those that must hold tags for it to
        for v in slots:
            needs[v] = []
        for b in fn.blocks:
            for i in b.code:
                if i.op == "mem.load" and i.a[0].v in slots:
                    loads[tmpname(i.r[0])] = i.a[0].v
                elif i.op == "phi" and i.t == "int":
                    needs[tmpname(i.r[0])] = []
        if len(loads) == 0:
            return
        bad: dict[str, bool] = {}
        for b in fn.blocks:
            for i in b.code:
                into = ""  # (the slot that i stores into, or the phi it is)
                if i.op == "mem.store" and i.a[0].v in slots:
                    into = i.a[0].v
                elif i.op == "phi" and i.t == "int":
                    into = tmpname(i.r[0])
                for j in range(len(i.a)):
                    v = i.a[j].v
                    held = into != "" and (i.op == "phi" or j == 1)
                    if held:
                        # (a value that the slot or the phi holds)
                        if v in loads:
                            needs[into].append(loads[v])
                        elif v in needs and v not in slots:
                            needs[into].append(v)
                        elif v not in self.tags and not (v in self.defs and self.defs[v].op == "union.tag"):
                            bad[into] = True
                    owner = loads[v] if v in loads else v if v in needs and v not in slots else ""
                    if owner == "":
                        continue
                    # (a use of a load of the slot owner, or of the phi owner)
                    if held:
                        needs[owner].append(into)
                    elif (i.op == "num.cmp" or i.op == "scalar.cmp") and (i.s == "==" or i.s == "!=" or i.s == "eq" or i.s == "ne") and len(i.a) == 2 and i.a[1 - j].v in self.tags:
                        continue
                    elif (i.op == "switch" and j == 0) or (i.op == "rt" and (i.s == "ubox" or i.s == "ubox_opt") and j == 0):
                        continue
                    else:
                        bad[owner] = True
        changed = len(bad) > 0
        while changed:
            changed = False
            for v in needs:
                if v not in bad:
                    for w in needs[v]:
                        if w in bad:
                            bad[v] = True
                            changed = True
                            break
        for v in loads:
            if loads[v] not in bad:
                self.tagvals[v] = True

    def transport_closure(self, i: Ins, vals: dict[str, bool], slots: dict[str, bool], bits: bool) -> None:
        r = tmpname(i.r[0]) if len(i.r) > 0 else ""
        if (i.op == "phi" or i.op == "select" or i.op == "slot.pack" or i.op == "cast") and (bits or (i.t == "int" or i.t == "%slot" or i.t.startswith("*"))):
            aa = i.a[1:] if i.op == "select" else i.a
            for a in aa:
                if a.v in vals:
                    vals[r] = True
            if r in vals and not bits:
                for a in aa:
                    if a.v.startswith("%"):
                        vals[a.v] = True
        if (i.op == "mem.load" or i.op == "mach.load"):
            if r in vals and not bits:
                slots[i.a[0].v] = True
            if i.a[0].v in slots:
                vals[r] = True
        if (i.op == "mem.store" or i.op == "mach.store"):
            if i.a[1].v in vals:
                slots[i.a[0].v] = True
            if not bits and i.a[0].v in slots and i.a[1].v.startswith("%"):
                vals[i.a[1].v] = True

    def runtime_type(self, i: Ins, t: str, at: int) -> str:
        # what an rt op's (or a list.load's) result (at 0) or operand at-1 of type t holds
        if len(i.a) == 0:
            return t
        receiver = self.native.get(i.a[0].v, "")
        if t == "S":
            return receiver if receiver != "" else t
        if at == 0 and receiver.startswith("list[") and (i.op == "list.load" or (i.op == "rt" and i.s == "list.get")):
            # The packed result still carries the receiver definition's semantic
            # element, independently of narrowed operand or result annotations
            # (the result alone: the index is an int, whatever the list holds).
            return targs(receiver)[0]
        if receiver.startswith("dict[") and (t == "*K" or t == "*V"):
            return targs(receiver)[0 if t == "*K" else 1]
        if (receiver.startswith("list[") or receiver.startswith("set[") or receiver.startswith("frozenset[") or receiver.startswith("aset[")) and t == "*T":
            return targs(receiver)[0]
        if i.op == "rt" and t.startswith("*") and i.s in RUNTIME:
            # (a packed slot of a type that Gen.instantiate gave in place of its signature's
            # variable: the item it holds, as the rules above read a variable's)
            if i.s not in self.sigs:
                self.sigs[i.s] = rtsig(i.s)
            sig = self.sigs[i.s]
            if at < len(sig) and rt_generic(sig[at]):
                return t[1:]
        return t

    def typebase(self, k: str, t: str) -> None:
        ts = self.type_domain(t)
        if len(ts) > 0:
            self.base[k] = ts

    def type_domain(self, t: str) -> list[str]:
        # Unreferenced declarations still contribute every member to the fallback
        # universe. Omitting their types could turn unknown facts into a proof.
        if t in self.domains:
            return self.domains[t]
        u = t[4:-1] if is_opt(t) else t
        ts: list[str] = []
        if is_union(u):
            ts = umembers(u)
        elif t != "" and not t.startswith("%") and not t.startswith("*") and not t.startswith("&") and t != "#":
            ts = [u]
        if len(ts) > 0:
            if (is_opt(t) or (is_union(u) and nullable_union_members(ts, self.classes))) and "None" not in ts:
                ts.append("None")
            ts.sort()
            for v in ts:
                if v not in self.full:
                    self.full.append(v)
            self.full.sort()
        self.domains[t] = ts
        return ts

    def item_slot(self, i: Ins, vtuple: bool, n: int) -> bool:
        # Does mach.addr i address an item's slot, as gen_seq_item's addresses do: words, at
        # an index of a fixed tuple's n items, or past a runtime-length tuple's length word and
        # identity companion pointer (index + 2: runtime.c's VTuple)? Not either header word, nor
        # bytes. Whether the item index is below the length is the loop's test (Loop.idx), as a
        # list.load's index is its caller's.
        if i.s != "int":
            return False
        k = i.a[1].v
        if not vtuple:
            return not k.startswith("-") and (k.startswith("%") or proof_number(k, 0, n - 1) >= 0)
        d = self.defs[k] if k in self.defs else None
        if d is None or d.op != "scalar.bin" or d.s != "add" or d.t != "int" or len(d.a) != 2:
            return False
        x = d.a[0].v if d.a[1].v == "2" else d.a[1].v if d.a[0].v == "2" else ""
        return x.startswith("%") or proof_number(x, 0, 1 << 62) >= 0

    def length_read(self, v: str) -> bool:
        # Is an integer machine load from v the length word of a tuple[T, ...] that may be None
        # (a field's, read after its test): no union's tag, though None and the tuple make two
        # members of v's domain. The compiler checks None before such a read where it must.
        t = self.declared(v)
        return is_opt(t) and t[4:-1].startswith("vtuple[")

    def length_header(self, s: UnionState, addr: str) -> bool:
        # Establish the owner of the integer length word from its
        # declaration or from the proved member of an unpacked union payload.
        # A machine load's result annotation alone cannot establish either.
        t = self.declared(addr)
        if has_length_word(t):
            return True
        if is_opt(t) and has_length_word(t[4:-1]):
            return s.dom(pkey("U:", addr)) == [t[4:-1]]
        i = self.defs[addr] if addr in self.defs else None
        return i is not None and i.op == "slot.unpack" and has_length_word(i.t) and i.a[0].v in self.raw and s.dom(pkey("B:", i.a[0].v)) == [i.t]

    def int_box(self, s: UnionState, addr: str) -> bool:
        # Is an integer machine load from addr the int that an int | None's box holds, read
        # where the box is proved not to be None (#2255)? The box's declaration establishes
        # the word, as a length word's owner does (length_header), never the load's own
        # annotation: an int read so is boxed into a union as it is (Gen.ubox), where a float's
        # or a bool's goes through slot.unpack, whose type is that op's own contract.
        return self.declared(addr) == "opt[int]" and s.dom(pkey("U:", addr)) == ["int"]

    def declared(self, v: str) -> str:
        # The type that value v's definition declares: a load's is that of its storage
        # (memtypes: a parameter's, a local's, a global's or a field's declaration), and a
        # transport's (phi, select, slot.pack, slot.unpack, cast) is the one its operands all declare
        # (declared_from), never the op's own annotation, which a narrower type could spell;
        # "" where that cannot be established. Else its definition's.
        if v not in self.declaredtypes:
            t = self.declared_from(v, {})
            self.declaredtypes[v] = t if t != "?" else ""
        return self.declaredtypes[v]

    def declared_from(self, v: str, seen: dict[str, bool]) -> str:
        # (declared) seen: the transports on the way to v. "?" for one of them again (a loop's
        # back edge, which brings what the other edges declare) and for None (null), which has
        # no items: they constrain nothing
        d = self.defs[v] if v in self.defs else None
        if v == "null":
            return "?"
        if d is not None and (d.op == "mem.load" or d.op == "mach.load"):
            return self.memtypes[d.a[0].v] if len(d.a) > 0 and d.a[0].v in self.memtypes else ""
        if d is not None and (d.op == "phi" or d.op == "select" or d.op == "slot.pack" or d.op == "slot.unpack" or d.op == "cast"):
            if v in seen:
                return "?"
            seen[v] = True
            t = "?"
            for a in d.a[1:] if d.op == "select" else d.a[:1] if d.op != "phi" else d.a:
                x = self.declared_from(a.v, seen)
                if x == "" or (x != "?" and t != "?" and x != t):
                    return ""
                t = x if x != "?" else t
            return t
        return self.native.get(v, "")

    def box_select(self, i: Ins) -> bool:
        # Is each of select i's values None or a box made here, whatever the select's type? (Gen.ubox
        # boxes an object that may be None so, in a select of the union's type: null, else its
        # box.) Its result is one of them, so it has their members and None whatever its condition
        # says of its object, a class whose domain has no None to select (a later read needs its
        # own None test). Any other value, a pointer of unknown provenance, leaves the result to
        # the select's own rule
        for a in i.a[1:]:
            d = self.defs[a.v] if a.v in self.defs else None
            while d is not None and d.op == "cast" and d.a[0].v in self.defs:
                d = self.defs[d.a[0].v]  # (a box read through a bits cast: Gen.settle)
            if a.v != "null" and (d is None or d.op != "rt" or (d.s != "ubox" and d.s != "ubox_opt")):
                return False
        return True

    def box(self, s: UnionState, v: str) -> str:
        k = pkey("U:", v)
        if v == "null":
            s.set(k, ["None"])
        elif v.startswith("@") and not v.startswith("@g.") and (k not in s.d or "None" in s.d[k]):
            # (a constant's symbol, a string's, a tuple's or a function's, is never None; a
            # global's, @g., is its storage's address, which a load reads. A string's key is
            # in no state an edge carries, UnionState.needed; another's outlives the blocks
            # that name it, so a join with a path that never named it, a loop's entry edge
            # with its back edge, leaves the key with every tag, None too: what the symbol
            # is does not depend on the path, so it is said again here)
            s.set(k, [t for t in self.full if t != "None"])
        return k

    def bits(self, s: UnionState, a: Val) -> str:
        k = pkey("B:", a.v)
        if self.integer(a.v):
            # A join may have forgotten an earlier use of this literal. Its kind
            # is intrinsic, unlike a transported register's possible payloads.
            s.set(k, ["int"])
            return k
        opaque = False
        if a.v in self.defs:
            opaque = (self.defs[a.v].op == "phi" or self.defs[a.v].op == "select" or self.defs[a.v].op == "mem.load" or self.defs[a.v].op == "mach.load" or self.defs[a.v].op == "union.payload" or self.defs[a.v].op == "union.raw" or self.defs[a.v].op == "slot.pack" or self.defs[a.v].op == "cast")
        if k not in s.d and (a.v not in self.bitsneeded or not opaque):
            t = self.native[a.v] if a.v in self.native else "int" if self.integer(a.v) else "?"
            s.set(k, [t])
        return k

    def yielded_int(self, addr: str) -> bool:
        # is addr word 0 of the promise of a generator that yields int (a gen.promise of a gen[int],
        # read at no offset): the word where each of its suspensions puts what it yields, which
        # gen.yield's own check holds to the generator's element type (gen_slots); an int's word is
        # the int itself, which next(), send(), a for statement and a delegating generator read
        # with mach.load (from_slot), where another type's has its slot.unpack. A promoting int's
        # word is only its low half, so a program that opts in to them keeps the general rule
        d = self.defs[addr] if addr in self.defs else None
        return d is not None and d.op == "gen.promise" and len(d.a) == 1 and is_gen(d.a[0].t) and gelem(d.a[0].t) == "int" and not int_program()

    def integer(self, v: str) -> bool:
        return (v[1:] if v.startswith("-") else v).isdigit()

    def tag(self, s: UnionState, v: str) -> str:
        k = pkey("T:", v)
        if self.integer(v):
            s.set(k, [self.tags[v] if v in self.tags else "?"])
        return k

    def env_word(self, v: str) -> bool:
        # is v a word loaded from the function's environment: a machine load at an address that
        # mach.addr makes in a value of type env (a closure's captured cells are such words)
        d = self.defs[v] if v in self.defs else None
        if d is None or d.op != "mach.load" or len(d.a) != 1 or d.a[0].v not in self.defs:
            return False
        e = self.defs[d.a[0].v]
        return e.op == "mach.addr" and len(e.a) > 0 and self.native.get(e.a[0].v, "") == "env"

    def killmem(self, s: UnionState, address: str = "", effects: int = -1, call: bool = False) -> None:
        # forget what storage that a write may change held: a store's to address (whose root, if
        # known, limits it), or a call's whose effects give the storage classes it writes (-1:
        # any). A global's storage changes only by a write of globals (wG), a field's that a
        # field key names only by one of objects (wO), and a cell's by one of objects too
        # (cells), but by no call where only its owner, which does not run then, stores it
        # (calm). A store to a slot that only loads and stores name (direct) changes that
        # slot alone, and one to any slot of the function (ownslots) no global, field or cell
        own = address in self.ownslots
        if effects & FXBIT["wG"] != 0 and not own:
            for v in list(s.loaded):
                if s.loaded[v].startswith("@g."):
                    del s.wloaded()[v]
        written = self.roots.get(address, "")
        # (a store to a field of an object of class c changes no field of an object that cannot
        # be the same object, of a class unrelated to c; a field key of a global's object is the
        # field of what the global holds, which a write of globals changes)
        d = self.defs[address] if address in self.defs else None
        c = d.a[0].t if d is not None and d.op == "field.addr" and d.a[0].t in self.kin else ""
        # (the keys of what memory holds are the state's to name, UnionState.mem, where it knows
        # them: every key otherwise. A block of many statements has a key for each value it has
        # made, and a look at them all for each call that may write made the proof's time grow
        # with the square of the block's length)
        named = s.private is not None
        keys = list(s.mem) if named else list(s.d)
        for k in keys:
            if k not in s.d:
                # (mem may still name a key that the domains have no more)
                del s.wmem()[k]
                continue
            gone = False
            if k.startswith("MF:"):
                if own or (c != "" and not self.kin[c].get(self.keyclass.get(k, ""), True)):
                    continue
                gone = effects == -1 or effects & FXBIT["wO"] != 0 or (k.startswith("MF:g.") and effects & FXBIT["wG"] != 0)
            elif (k.startswith("MU:") or k.startswith("MB:") or k.startswith("MT:")) and k[3:] not in self.private:
                if effects != -1 and effects & FXBIT["wG"] == 0 and k[3:].startswith("@g."):
                    continue
                if own and (k[3:] in self.cells or k[3:].startswith("@g.")):
                    continue
                if address == "" and effects != -1 and effects & FXBIT["wO"] == 0 and k[3:] in self.cells:
                    continue
                if call and k[3:] in self.calm:
                    continue
                root = self.roots.get(k[3:], "")
                gone = root == written if address in self.direct else written == "" or root == "" or root == written
            if gone:
                s.forget(k)
                if named:
                    del s.wmem()[k]

    def field_key(self, s: UnionState, obj: str, index: int, cls: str) -> str:
        # Share facts between separate loads of the same private slot or global
        # only while it still holds that object. Otherwise a field of a value
        # can be shared only with another use of that very SSA value.
        if not (obj in self.defs or (obj.startswith("%a") and obj[2:].isdigit())):
            return ""
        base = s.loaded.get(obj, obj)
        owner = base[1:]
        key = "MF:" + owner + "#" + str(index)
        if key not in self.keyclass:
            if owner not in self.keys_by_owner:
                self.keys_by_owner[owner] = []
            self.keys_by_owner[owner].append(key)
        self.keyclass[key] = cls
        return key

    def forget_fields(self, s: UnionState, slot: str) -> None:
        # Only this owner's field keys can name a field of the old object.
        owner = slot[1:]
        if owner in self.keys_by_owner:
            for k in self.keys_by_owner[owner]:
                if k in s.d:
                    s.forget(k)

    def compare(self, s: UnionState, r: str, key: str, allowed: list[str], equal: bool) -> None:
        domain = s.dom(key)
        yes = intersect_tags(domain, allowed)
        no = [t for t in domain if t not in allowed]
        bt: dict[str, list[str]] = {}
        bf: dict[str, list[str]] = {}
        if yes != domain:
            bt[key] = yes
        if no != domain:
            bf[key] = no
        rep = s.eq.get(key, key)
        for k in s.eq:
            if s.eq[k] == rep:
                yt = intersect_tags(s.dom(k), yes)
                nt = intersect_tags(s.dom(k), no)
                if yt != s.dom(k):
                    bt[k] = yt
                if nt != s.dom(k):
                    bf[k] = nt
        s.put_bool(r, (2 if len(yes if equal else no) > 0 else 0) | (1 if len(no if equal else yes) > 0 else 0), bt if equal else bf, bf if equal else bt)

    def error(self, b: str, message: str) -> None:
        self.badblocks.append(b)
        self.bad.append(message)

    def checkbits(self, s: UnionState, v: str, t: str, b: str, op: str) -> None:
        if v in self.raw and s.dom(pkey("B:", v)) != [t]:
            self.error(b, op + " interprets payload " + v + " as " + t + " without its tag proof")

    def check_some(self, s: UnionState, a: Val, b: str, where: str) -> None:
        # an operand that reads a value of type opt[U] at a type without None (ircheck.optional_reads)
        # needs facts that it is not None: a test, on every path to the read, of it or of what it
        # was loaded from since the last store there (facts that no path has, as where a select's
        # condition never selects the value, need none)
        if s.live and a.v in self.narrowed and a.t in self.narrowed[a.v] and "None" in s.dom(self.box(s, a.v)):
            self.error(b, where + " reads " + a.v + " as " + a.t + " without a proof that it is not None")
        # (an operand that reads a closed union's box at a union without some of its members
        # needs facts that the box holds none of those: tests of its tag)
        if s.live and a.v in self.ureads and a.t in self.ureads[a.v]:
            allowed = self.type_domain(a.t)
            outside = [t for t in s.dom(self.box(s, a.v)) if t not in allowed]
            if len(outside) > 0:
                self.error(b, where + " reads " + a.v + " as " + a.t + " without a proof that it holds no " + outside[0])

    def check_phis(self, starts: dict[str, UnionState]) -> None:
        # a phi reads its operand on the edge from the block that the operand's label names: each
        # such read that narrows is checked with the facts on that edge, as transfer checks the
        # reads of other ops with the facts before them
        for label in starts:
            if label not in self.phireads:
                continue
            dests: list[str] = []
            edges: list[UnionState] = []
            self.flow(self.fn.blocks[self.blocks[label]], starts[label].clone(), dests, edges)
            for j in range(len(dests)):
                if not edges[j].live or dests[j] not in self.blocks:
                    continue
                for i in self.fn.blocks[self.blocks[dests[j]]].code:
                    if i.op != "phi":
                        break
                    if label in i.b:
                        self.check_some(edges[j], i.a[i.b.index(label)], dests[j], "phi operand from " + label)

    def transfer(self, s: UnionState, i: Ins, b: str, checking: bool) -> None:
        if s.private is None:
            # (the worklist's first facts and a test's are made without it)
            s.index(self.private)
        op = i.op
        a = i.a
        r = tmpname(i.r[0]) if len(i.r) > 0 else ""
        if checking and (len(self.narrowed) > 0 or len(self.ureads) > 0) and op != "phi":
            for j in range(len(a)):
                optional = a[j].v in self.narrowed and a[j].t in self.narrowed[a[j].v]
                union = a[j].v in self.ureads and a[j].t in self.ureads[a[j].v]
                if not optional and not union:
                    continue
                if (op == "union.tag" or op == "union.payload" or op == "union.raw") and j == 0 and (not union or op == "union.payload"):
                    continue  # (their own nonnull and tag proofs below name the read more closely)
                # (a select's value reads count where its condition selects them, as for a phi)
                facts = s.conditional(a[0].v, j == 1) if op == "select" and j > 0 else s
                self.check_some(facts, a[j], b, op + " operand " + str(j))
        for n in i.r:
            v = tmpname(n)
            if v in self.fieldobjs:
                self.forget_fields(s, v)  # a loop may redefine the SSA value
                if v in s.loaded:
                    del s.wloaded()[v]
            if self.native[v] == "bool":
                s.drop_bool(v)
        if (op != "phi" and op != "select" and op != "mem.load" and op != "mach.load" and op != "union.payload" and op != "union.raw" and op != "slot.pack" and op != "cast"):
            for n in i.r:
                v = tmpname(n)
                if v in self.bitsneeded:
                    s.set(pkey("B:", v), [self.native[v]])
        if checking:
            for operand in a:
                if operand.v in self.addresses:
                    self.error(b, "union payload address " + operand.v + " escapes its extraction")
        if (op == "union.tag" or op == "union.payload" or op == "union.raw"):
            u = self.box(s, a[0].v)
            d = s.dom(u)
            if checking and "None" in d:
                self.error(b, op + " needs a nonnull proof for " + a[0].v)
            if op == "union.tag":
                s.copy(pkey("T:", r), u)
            else:
                s.copy(pkey("B:", tmpname(i.r[1])), u)
                if checking and op == "union.payload" and d != [i.s]:
                    self.error(b, "union.payload needs tag " + i.s + " for " + a[0].v)
            return
        if op == "field.addr" and len(self.narrowed) > 0 and pkey("MU:", r) in self.base:
            key = self.field_key(s, a[0].v, i.k, a[0].t)
            if key != "":
                if key not in s.d:
                    s.set(key, self.base[pkey("MU:", r)])
                s.copy(pkey("MU:", r), key)
        if (op == "mem.load" or op == "mach.load"):
            addr = a[0].v
            if r in self.fieldobjs and (addr in self.private or addr.startswith("@g.")):
                s.wloaded()[r] = addr
            if op == "mach.load" and i.t == "int":
                tracked = pkey("U:", addr) in self.base or pkey("U:", addr) in s.d
                if (r in self.bitsneeded or tracked) and self.length_header(s, addr):
                    if r in self.bitsneeded:
                        s.set(pkey("B:", r), ["int"])
                    return
                if tracked and not self.length_read(addr):
                    u = self.box(s, addr)
                    if checking and "None" in s.dom(u):
                        self.error(b, "mach.load needs a nonnull proof for " + addr)
                    s.copy(pkey("T:", r), u)
                    if r in self.bitsneeded and self.int_box(s, addr):
                        s.set(pkey("B:", r), ["int"])
                    return
            if pkey("U:", r) in self.base:
                mk = pkey("MU:", addr)
                if mk not in s.d:
                    s.set(mk, self.base[mk] if mk in self.base else self.base[pkey("U:", r)])
                s.copy(pkey("U:", r), mk)
            if r in self.tagvals:
                s.copy(pkey("T:", r), "MT:" + addr)
            if r in self.bitsneeded and op == "mach.load" and i.t == "int" and self.yielded_int(addr):
                s.set(pkey("B:", r), ["int"])
            elif r in self.bitsneeded:
                s.copy(pkey("B:", r), "MB:" + addr)
            return
        if (op == "mem.store" or op == "mach.store"):
            addr = a[0].v
            v = a[1].v
            t = a[1].t
            if addr not in self.private:
                self.killmem(s, addr)
            else:
                self.forget_fields(s, addr)
                for obj in list(s.loaded):
                    if s.loaded[obj] == addr:
                        del s.wloaded()[obj]
            if pkey("MU:", addr) in self.base or pkey("U:", v) in self.base or pkey("U:", v) in s.d:
                s.copy(pkey("MU:", addr), self.box(s, v))
            else:
                s.forget(pkey("MU:", addr))
            if addr in self.tagslots:
                s.copy("MT:" + addr, self.tag(s, v))
            if addr in self.bitsslots:
                payload = self.bits(s, a[1])
                source = self.defs[v] if v in self.defs else None
                generic = source is not None and (source.op == "list.load" or (source.op == "rt" and (source.s == "list.get" or source.s == "list.pop" or source.s == "dict.get" or source.s == "dict.pop" or source.s == "set.pop")))
                if v not in self.raw and generic and self.native.get(v, "") in ["T", "K", "V", "*T", "*K", "*V"] and addr in self.memtypes:
                    # Generic runtime element results are instantiated by native
                    # storage declarations. Container element typing is its own
                    # contract; opaque union payloads never use this boundary.
                    s.set("MB:" + addr, [self.memtypes[addr]])
                else:
                    s.copy("MB:" + addr, payload)
            if checking and v in self.raw and addr not in self.private:
                self.checkbits(s, v, t, b, op)
            return
        if op == "rt" and i.s == "box":
            payload = self.bits(s, a[0])
            domain = s.dom(payload)
            scalar = len(domain) == 1 and (domain[0] == "int" or domain[0] == "float" or domain[0] == "bool")
            if checking and a[0].v in self.raw and not scalar:
                self.error(b, "box needs a proved scalar payload type")
            if scalar or a[0].v in self.raw:
                s.copy(pkey("U:", r), payload)
            else:
                # Native scalar boxing may consume a generic runtime container result.
                # Container typing proves its scalar kind; this proof must not invent
                # a more precise member from the runtime signature's T/V placeholders.
                s.set(pkey("U:", r), ["bool", "float", "int"])
        elif op == "rt" and i.s == "big.box":
            s.set(pkey("U:", r), [BIG])  # (a promoting int's box, never None: bigints.py)
        elif op == "rt" and (i.s == "ubox" or i.s == "ubox_opt"):
            t = self.tag(s, a[0].v)
            d = s.dom(t)
            if checking and i.s == "ubox":
                p = self.bits(s, a[1])
                pd = s.dom(p)
                tr = s.eq[t] if t in s.eq else t
                pr = s.eq[p] if p in s.eq else p
                if d != pd or (len(d) > 1 and tr != pr):
                    self.error(b, "ubox needs matching tag and payload provenance")
            s.copy(pkey("U:", r), t)
            if i.s == "ubox_opt" and "None" not in d:
                nd = [v for v in d]
                nd.append("None")
                nd.sort()
                s.set(pkey("U:", r), nd)
        elif op == "slot.pack":
            if pkey("U:", r) in self.base or pkey("U:", a[0].v) in s.d:
                s.copy(pkey("U:", r), self.box(s, a[0].v))
            if a[0].v in self.raw:
                s.copy(pkey("B:", r), self.bits(s, a[0]))
            else:
                s.set(pkey("B:", r), [a[0].t])
        elif op == "cast":
            # (the value it reads, at another type: lowering erases it, and its uses read that value)
            if pkey("U:", r) in self.base or pkey("U:", a[0].v) in s.d:
                s.copy(pkey("U:", r), self.box(s, a[0].v))
            if r in self.bitsneeded:
                s.copy(pkey("B:", r), self.bits(s, a[0]))
            if r in self.tagvals:
                s.copy(pkey("T:", r), self.tag(s, a[0].v))
        elif op == "slot.unpack":
            if pkey("U:", r) in self.base:
                # (a word's facts, but a machine word's, "%int", as a value of a type that is no
                # union: that type's own domain, which its static type says of it)
                if pkey("U:", a[0].v) in s.d and (is_union(unopt(i.t)) or "%int" not in s.dom(pkey("U:", a[0].v))):
                    s.copy(pkey("U:", r), pkey("U:", a[0].v))
                else:
                    s.set(pkey("U:", r), self.base[pkey("U:", r)])
            if checking:
                self.checkbits(s, a[0].v, i.t, b, op)
            if (i.t == "str" or i.t == "bytes") and a[0].v in self.raw and pkey("U:", r) in self.base:
                s.copy(pkey("U:", r), pkey("B:", a[0].v))
        elif (op == "num.cmp" or op == "scalar.cmp") and (i.s == "==" or i.s == "!=" or i.s == "eq" or i.s == "ne") and not (a[0].t == "%ptr" and (a[0].v == "null" or a[1].v == "null")):
            x = a[0].v
            y = a[1].v
            if self.integer(x):
                tmp = x
                x = y
                y = tmp
            if x in self.tagvals and self.integer(y):
                self.compare(s, r, self.tag(s, x), [self.tags[y] if y in self.tags else "?"], (i.s == "==" or i.s == "eq"))
        elif (op == "ptr.cmp" or (op == "scalar.cmp" and (i.s == "eq" or i.s == "ne") and a[0].t == "%ptr")) and (a[0].v == "null" or a[1].v == "null"):
            # (a test of a reference against None, also of its pointer as a machine word)
            v = a[0].v if a[1].v == "null" else a[1].v
            if pkey("U:", v) in self.base or pkey("U:", v) in s.d:
                self.compare(s, r, self.box(s, v), ["None"], i.s == "==" or i.s == "eq")
        elif op == "scalar.bin" and i.t == "bool":
            x = a[0].v
            y = a[1].v
            if i.s == "xor" and y == "true":
                s.boolean(r, s.conditional(x, False), s.conditional(x, True))
            elif (i.s == "or" or i.s == "and"):
                xt = s.conditional(x, True)
                xf = s.conditional(x, False)
                yt = s.conditional(y, True)
                yf = s.conditional(y, False)
                if i.s == "or":
                    xf.cond(y, False)
                    s.boolean(r, union_join(xt, yt), xf)
                else:
                    xt.cond(y, True)
                    s.boolean(r, xt, union_join(xf, yf))
        elif op == "select" and self.box_select(i):
            s.set(pkey("U:", r), union_tags(s.dom(self.box(s, a[1].v)), s.dom(self.box(s, a[2].v))))
        elif op == "select":
            yes = s.conditional(a[0].v, True)
            no = s.conditional(a[0].v, False)
            if pkey("U:", r) in self.base:
                yes.copy(pkey("U:", r), self.box(yes, a[1].v))
                no.copy(pkey("U:", r), self.box(no, a[2].v))
            if r in self.bitsneeded:
                yes.copy(pkey("B:", r), self.bits(yes, a[1]))
                no.copy(pkey("B:", r), self.bits(no, a[2]))
            if r in self.tagvals:
                yes.copy(pkey("T:", r), self.tag(yes, a[1].v))
                no.copy(pkey("T:", r), self.tag(no, a[2].v))
            q = union_join(yes, no)
            s.adopt(q)
        elif r != "" and pkey("U:", r) in self.base:
            s.set(pkey("U:", r), self.base[pkey("U:", r)])
        if checking:
            for j in range(len(a)):
                operand = a[j]
                transport = (op == "phi" or op == "select" or op == "slot.pack" or op == "slot.unpack" or op == "mem.load" or op == "mach.load" or op == "cast") or (op == "rt" and ((i.s == "ubox" and j == 1) or (i.s == "box" and j == 0)))
                if not transport:
                    t = self.runtime_type(i, operand.t, j + 1) if op == "rt" else operand.t
                    if op == "tuple.store" and j == 1 and t.startswith("*"):
                        # (a fixed tuple's item slot is its item's packed slot, *T, which Gen.verify
                        # holds the operand to: the payload of a member T is one, #1360)
                        t = t[1:]
                    if op == "gen.yield" and j == 0 and is_gen(self.fn.f.ret):
                        # (the word a suspension yields is its value as the generator's element
                        # type, gen_slots, which its consumer's slot.unpack reads)
                        t = gelem(self.fn.f.ret)
                    self.checkbits(s, operand.v, t, b, op)
        if (op == "rt" or op == "call" or op == "icall" or op == "init" or op == "gen.resume"):
            effects = self.call_effects(i)
            if effects < 0 or effects & (RAWW | FXBIT["wG"]) != 0:
                self.killmem(s, "", effects & (RAWW | FXBIT["wG"]) if effects >= 0 else -1, True)
            elif effects & FXBIT["wB"] != 0 and len(a) > 0 and a[-1].v in self.ownslots:
                # (its callee's store of the result's identity box, through the slot passed last)
                self.killmem(s, a[-1].v)
        elif op == "gen.yield" or op == "gen.start" or op == "gen.drop":
            # (where the generator suspends, other code runs before it goes on, and so may a
            # generator it drops, in its finally code: any global or field may be stored, and memory
            # a slot's address went to; its own private slots stay as they were, and so do its
            # closure's cells: yieldcells)
            kept: list[str] = []
            domains: list[list[str]] = []
            for c in self.yieldcells:
                for k in (pkey("MU:", c), pkey("MB:", c), pkey("MT:", c)):
                    if k in s.d:
                        kept.append(k)
                        domains.append(s.dom(k))
            self.killmem(s, "", -1)
            for j in range(len(kept)):
                s.set(kept[j], domains[j])

    def call_effects(self, i: Ins) -> int:
        # call op i's effects (FX bits), or -1 where they are not known: it may write and raise
        if i.op in self.calls and i.s in self.calls[i.op] and i.x in self.calls[i.op][i.s]:
            return self.calls[i.op][i.s][i.x]
        return -1

    def edge(self, s: UnionState, frm: str, to: str) -> UnionState:
        # (s is this edge's own facts, which become the target's: dataflow.forward_fixpoint)
        z = s
        code = self.fn.blocks[self.blocks[to]].code
        if len(code) == 0 or code[0].op != "phi":
            # (no phi to assign: the tables below would stay empty, #1644)
            z.retain(self.livevalues[to])
            return z
        dests: list[str] = []
        srcs: list[str] = []
        bools: list[str] = []
        bsources: list[str] = []
        for i in self.fn.blocks[self.blocks[to]].code:
            if i.op != "phi":
                break
            if frm not in i.b:
                continue
            a = i.a[i.b.index(frm)]
            r = tmpname(i.r[0])
            if r in self.fieldobjs:
                self.forget_fields(z, r)
            if i.t == "bool":
                bools.append(r)
                bsources.append(a.v)
            if pkey("U:", r) in self.base:
                dests.append(pkey("U:", r))
                srcs.append(self.box(z, a.v))
            if r in self.bitsneeded:
                dests.append(pkey("B:", r))
                srcs.append(self.bits(z, a))
            if r in self.tagvals:
                dests.append(pkey("T:", r))
                srcs.append(self.tag(z, a.v))
        for j in range(len(dests)):
            z.copy(pkey("phi:", dests[j]), srcs[j])
        bc: list[UnionState] = []
        for j in range(len(bools)):
            q = z.clone()
            q.boolcopy(bools[j], bsources[j])
            # A loop's saved boolean can refer to the previous values of its
            # phi destinations. Do not restore those implications after the
            # simultaneous assignments. Only captured incoming-value facts
            # describe the new destinations, including a paired value/guard.
            for facts in [q.yes_of(bools[j]), q.no_of(bools[j])]:
                for k in dests:
                    if k in facts:
                        del facts[k]
                    if pkey("phi:", k) in facts:
                        facts[k] = facts[pkey("phi:", k)]
                        del facts[pkey("phi:", k)]
            bc.append(q)
        for k in dests:
            z.copy(k, pkey("phi:", k))
        for k in dests:
            z.forget(pkey("phi:", k))
        for j in range(len(bools)):
            k = bools[j]
            z.put_bool(k, bc[j].tmask(k, -1), bc[j].yes_of(k), bc[j].no_of(k))
        z.retain(self.livevalues[to])
        return z

    def handler_facts(self, s: UnionState, i: Ins) -> UnionState:
        # the facts on the edge from op i, which may raise, to its block's landing block: those
        # after the op, s, whose transfer has forgotten what its effects may write. An op that
        # raises has written no more than that, and the ops after it in the block have not run.
        # (Forgetting every storage fact here, as before, lost a closure's test of its cell for a
        # read in an except clause, #2277)
        return s.conditional(i.a[0].v, True) if i.op == "check" else s.clone()

    def flow(self, b: Blk, s: UnionState, dests: list[str], edges: list[UnionState]) -> None:
        # one block for the worklist (dataflow.forward_fixpoint): s, the facts at the block's
        # start, goes through its ops, and each edge that leaves it joins dests and edges with
        # facts of its own, the last of them s itself
        label = b.label
        for i in b.code:
            if i.op == "phi":
                continue
            self.transfer(s, i, label, False)
            call = (i.op == "rt" or i.op == "call" or i.op == "icall" or i.op == "init" or i.op == "gen.resume")
            throwing = (i.op == "raise" or i.op == "throw" or i.op == "check") or (call and (self.call_effects(i) < 0 or self.call_effects(i) & FXBIT["R"] != 0))
            if b.handler != "" and throwing:
                dests.append(b.handler)
                edges.append(self.handler_facts(s, i))
        last = b.code[-1]
        if last.op == "cbr":
            v = last.a[0].v
            dests.extend(last.b)
            edges.append(s.conditional(v, True, truth_read(self.fn, self.blocks, self.livevalues, v, label, last.b[0])))
            s.cond(v, False, truth_read(self.fn, self.blocks, self.livevalues, v, label, last.b[1]))
            edges.append(s)
        elif last.op == "check":
            v = last.a[0].v
            dests.append(last.b[0])
            ck = last.x if last.x != "" else last.s
            if ck in self.fn.cold:
                edges.append(s.conditional(v, False, truth_read(self.fn, self.blocks, self.livevalues, v, label, self.fn.cold[ck])))
                dests.append(self.fn.cold[ck])
                s.cond(v, True, truth_read(self.fn, self.blocks, self.livevalues, v, label, last.b[0]))
            else:
                s.cond(v, False, truth_read(self.fn, self.blocks, self.livevalues, v, label, last.b[0]))
            edges.append(s)
        elif last.op == "switch" and last.a[0].v in self.tagvals:
            key = self.tag(s, last.a[0].v)
            default = s.clone()
            dests.extend(last.b)
            edges.append(default)
            for j in range(1, len(last.a)):
                arm = s.clone()
                literal = last.a[j].v
                # Only canonical, known tag IDs establish an exact member.
                # Other spellings and the many unknown IDs grouped by '?'
                # remain conservative on both the case and default edges.
                if literal in self.tags:
                    member = self.tags[literal]
                    arm.narrow(key, [member])
                    default.narrow(key, [t for t in default.dom(key) if t != member])
                edges.append(arm)
        else:
            for j in range(len(last.b)):
                dests.append(last.b[j])
                edges.append(s if j == len(last.b) - 1 else s.clone())

    def run(self) -> None:
        starts = forward_fixpoint(self)
        if len(self.phireads) > 0:
            self.check_phis(starts)
