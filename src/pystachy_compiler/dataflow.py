"""Shared control flow, liveness and worklist for forward analyses of typed IR.

The closed-union and dynamic-payload proofs (union_proof.py, dynamic_proof.py) walk one
control-flow graph: a block's terminator labels, the landing block of the try statement that
covers it (Blk.handler, until eh_ir makes invokes) and a check's cold block. They drop the
facts of values nothing can read any more, and they join facts over a worklist until stable.
Those three parts are here once. An analysis keeps what is its own: how a block changes its
facts and which edges leave it (flow), how an edge carries facts into a block's phis (edge)
and what it reports once the facts are stable (transfer, checking).
"""
from __future__ import annotations

from src.pystachy_compiler.ir import Blk, IFn, Ins, slot_register, tmpname
from src.pystachy_compiler.union_state import LiveAt, UnionState, union_join


def flow_targets(fn: IFn, b: Blk) -> list[str]:
    # the labels control may go to from b: its terminator's, the landing block of the try
    # statement that covers it (an op of it that raises goes there) and its check's cold block.
    # A label that names no block of fn is the caller's to skip. (Where there are only the
    # terminator's, they are its own list, which callers read and never change: the verifier
    # asks for every block's after each pass, PYSTACHY_IRCHECK, #1644)
    last = b.code[-1]
    cold = ""
    if last.op == "check":
        key = last.x if last.x != "" else last.s
        if key in fn.cold:
            cold = fn.cold[key]
    if b.handler == "" and cold == "":
        return last.b
    targets = [v for v in last.b]
    if b.handler != "":
        targets.append(b.handler)
    if cold != "":
        targets.append(cold)
    return targets


def truth_read(fn: IFn, blocks: dict[str, int], live: dict[str, LiveAt], v: str, frm: str, to: str) -> bool:
    # may the edge from block frm to block to read what a branch on boolean v learns of v's truth:
    # where v is live at to or a phi of to takes it from frm. Elsewhere the edge's retain drops
    # it at once, so a branch need not write it (UnionState.cond's kept, #1644)
    if to not in blocks or live[to].has(v):
        return True
    for i in fn.blocks[blocks[to]].code:
        if i.op != "phi":
            break
        if frm in i.b and i.a[i.b.index(frm)].v == v:
            return True
    return False


def live_values(fn: IFn, blocks: dict[str, int]) -> dict[str, LiveAt]:
    # the values (%tN, parameters, slot addresses) that some path may still read from each
    # block's first op that is no phi, by label: blocks gives each label's position in
    # fn.blocks. A block's phis have their values by then, so a phi that is read counts there
    # as any value does; on an edge into the block it is that edge's operand that is read.
    # Each block's values start as those it reads before it defines them and only grow, so the
    # iteration reaches the least solution. (The values are numbered once, with the block that
    # defines each; where two blocks define a value, live_values_by_block reads each block's)
    # A slot that only its own loads and stores name (stored, below) is read where a load may
    # still read what it holds: a store there gives it its contents, as an op gives a value its
    # own, and names the slot without reading them. The proofs' facts of such a slot say what
    # it holds, which only a load reads; kept wherever its address was still named, the facts
    # of each of a loop's N locals stayed in every block of the loop, and the proof's time and
    # memory grew with the square of N (#2264)
    stored = slot_registers(fn)
    number: dict[str, int] = {}
    definer: list[int] = []
    # (Only a value that some block reads before it has defined it, or that a phi takes, is ever
    # read from a block's start, and only those get a bit: index. The rest, each read only after
    # its own block defined it, are most values of straight-line code, and a bit for each of
    # them in each block made the two tables grow with the square of a long function: 73 MiB
    # for 9,000 blocks of 17,000 values, 14 MiB for the 3,200 of them that are numbered now)
    crosses: list[bool] = []
    for bn in range(len(fn.blocks)):
        for i in fn.blocks[bn].code:
            for j in range(len(i.a)):
                a = i.a[j]
                if a.v.startswith("%"):
                    if a.v not in number:
                        number[a.v] = len(definer)
                        definer.append(-1)
                        crosses.append(False)
                    k = number[a.v]
                    # (the block has defined it by now where it is its definer: the ops are read
                    # in order, and a second definer leaves by live_values_by_block below)
                    if i.op == "phi" or definer[k] != bn:
                        crosses[k] = True
                    if a.v in stored and (j != 0 or (i.op != "mem.load" and i.op != "mem.store")):
                        del stored[a.v]  # (another op has its address, and may read it anywhere)
            for n in i.r:
                v = tmpname(n)
                if v not in number:
                    number[v] = len(definer)
                    definer.append(-1)
                    crosses.append(False)
                if i.op != "phi":
                    k = number[v]
                    if definer[k] != -1 and definer[k] != bn:
                        return live_sets(live_values_by_block(fn, blocks, stored_slots(fn)))
                    definer[k] = bn
    index: dict[str, int] = {}
    defined: list[int] = []
    for v in number:
        if crosses[number[v]]:
            index[v] = len(defined)
            defined.append(definer[number[v]])
    width = (len(defined) + 31) >> 5
    words = [0] * (len(fn.blocks) * width)
    defs = [0] * (len(fn.blocks) * width)
    for n in range(len(defined)):
        if defined[n] >= 0:
            defs[defined[n] * width + (n >> 5)] |= 1 << (n & 31)
    # (the slots that stores give their contents: where control leaves a block for its try
    # statement's landing block, an op that raised before the block's store left a slot as the
    # block found it, so on that edge the block gives none of them, held below)
    slots = [0] * width
    for v in stored:
        if v in index:
            slots[index[v] >> 5] |= 1 << (index[v] & 31)
    # (what each block reads before it defines it: a value it defines later is read here too)
    seen = [-1] * len(defined)
    targets: list[list[str]] = []
    # (the words of each block's row that hold a bit, in the order they first did. A block reads
    # few of a long function's values, so an edge below is followed by those words of its target
    # and not by every word of the row, which cost each of N statements' blocks N bits, #2264)
    held_words: list[list[int]] = []
    for bn in range(len(fn.blocks)):
        b = fn.blocks[bn]
        mine: list[int] = []
        for i in b.code:
            if i.op == "phi":
                continue
            if i.op == "mem.store" and len(i.a) > 0 and i.a[0].v in stored:
                # (it reads its other operands, then the slot has what it stores)
                for j in range(1, len(i.a)):
                    a = i.a[j]
                    if a.v in index and seen[index[a.v]] != bn:
                        n = index[a.v]
                        if words[bn * width + (n >> 5)] == 0:
                            mine.append(n >> 5)
                        words[bn * width + (n >> 5)] |= 1 << (n & 31)
                n = index[i.a[0].v]
                seen[n] = bn
                defs[bn * width + (n >> 5)] |= 1 << (n & 31)
                continue
            for a in i.a:
                if a.v in index and seen[index[a.v]] != bn:
                    n = index[a.v]
                    if words[bn * width + (n >> 5)] == 0:
                        mine.append(n >> 5)
                    words[bn * width + (n >> 5)] |= 1 << (n & 31)
            for n in i.r:
                v = tmpname(n)
                if v in index:
                    seen[index[v]] = bn
        held_words.append(mine)
        # (the targets themselves where each is a block, as in IR that verifies: only read, #1644)
        ts = flow_targets(fn, b)
        known = True
        for t in ts:
            known = known and t in blocks
        targets.append(ts if known else [t for t in ts if t in blocks])
    # (a target's row as an edge into its phis reads it: all zero between two edges)
    incoming = [0] * width
    changed = True
    while changed:
        changed = False
        for bn in range(len(fn.blocks) - 1, -1, -1):
            b = fn.blocks[bn]
            mine = held_words[bn]
            for target in targets[bn]:
                at = blocks[target]
                code = fn.blocks[at].code
                source = words
                start = at * width
                # (the words to read: the target's, and with phis those their operands are in)
                read = held_words[at]
                phis = len(code) > 0 and code[0].op == "phi"
                if phis:
                    read = []
                    for w in held_words[at]:
                        incoming[w] = words[start + w]
                        read.append(w)
                    source = incoming
                    start = 0
                    # (the phis take their operands together, on the edge: each read phi's result
                    # is cleared before any operand is set, so that one phi's operand that is
                    # another's result stays read, as a swap's does, #2274)
                    taken: list[Ins] = []
                    for i in code:
                        if i.op != "phi":
                            break
                        # (a phi that nothing reads has no bit)
                        if tmpname(i.r[0]) not in index:
                            continue
                        r = index[tmpname(i.r[0])]
                        if (incoming[r >> 5] >> (r & 31)) & 1 != 0:
                            incoming[r >> 5] &= ~(1 << (r & 31))
                            taken.append(i)
                    for i in taken:
                        if b.label in i.b:
                            v = i.a[i.b.index(b.label)].v
                            if v.startswith("%"):
                                w = index[v] >> 5
                                # (a word that a phi's result left empty is listed again: read
                                # twice, it adds nothing the second time)
                                if incoming[w] == 0:
                                    read.append(w)
                                incoming[w] |= 1 << (index[v] & 31)
                # (a block that loops to itself without phis reads its own values here, all of
                # which it already has, so nothing is added to the values being read, nor to
                # the list of its words that is being read)
                held = target == b.handler
                for w in read:
                    given = defs[bn * width + w]
                    if held:
                        given &= ~slots[w]
                    have = words[bn * width + w]
                    add = source[start + w] & ~given & ~have
                    if add != 0:
                        if have == 0:
                            mine.append(w)
                        words[bn * width + w] = have | add
                        changed = True
                if phis:
                    for w in read:
                        incoming[w] = 0
    live: dict[str, LiveAt] = {}
    for bn in range(len(fn.blocks)):
        live[fn.blocks[bn].label] = LiveAt(index, words, bn * width)
    return live


def live_sets(tables: dict[str, dict[str, bool]]) -> dict[str, LiveAt]:
    # live_values of tables of each block's values (live_values_by_block's)
    index: dict[str, int] = {}
    for label in tables:
        for v in tables[label]:
            if v not in index:
                index[v] = len(index)
    width = (len(index) + 31) >> 5
    words = [0] * (len(tables) * width)
    live: dict[str, LiveAt] = {}
    k = 0
    for label in tables:
        for v in tables[label]:
            words[k * width + (index[v] >> 5)] |= 1 << (index[v] & 31)
        live[label] = LiveAt(index, words, k * width)
        k += 1
    return live


def slot_registers(fn: IFn) -> dict[str, bool]:
    # the registers of fn's slots: live_values' stored, until an op that is no load or store of
    # a slot names it
    found: dict[str, bool] = {}
    for i in fn.slots:
        found[slot_register(i)] = True
    return found


def stored_slots(fn: IFn) -> dict[str, bool]:
    # the slots that only their own loads and stores name, as the address they read or write:
    # live_values' stored, for live_values_by_block
    stored = slot_registers(fn)
    for b in fn.blocks:
        for i in b.code:
            for j in range(len(i.a)):
                v = i.a[j].v
                if v in stored and (j != 0 or (i.op != "mem.load" and i.op != "mem.store")):
                    del stored[v]
    return stored


def live_values_by_block(fn: IFn, blocks: dict[str, int], stored: dict[str, bool]) -> dict[str, dict[str, bool]]:
    # live_values, with a table of each block's own definitions: for a value that two blocks define
    # the values (%tN, parameters, slot addresses) that some path may still read from each
    # block's first op that is no phi, by label: blocks gives each label's position in
    # fn.blocks. A block's phis have their values by then, so a phi that is read counts there
    # as any value does; on an edge into the block it is that edge's operand that is read.
    # Each block's values start as those it reads before it defines them and only grow, so the
    # iteration reaches the least solution without copying a block's values on every pass
    live_at: dict[str, dict[str, bool]] = {}
    defined: dict[str, dict[str, bool]] = {}
    targets: list[list[str]] = []
    for b in fn.blocks:
        uses: dict[str, bool] = {}
        here: dict[str, bool] = {}
        for i in b.code:
            if i.op == "phi":
                continue
            store = i.op == "mem.store" and len(i.a) > 0 and i.a[0].v in stored
            for j in range(1 if store else 0, len(i.a)):
                a = i.a[j]
                if a.v.startswith("%") and a.v not in here:
                    uses[a.v] = True
            if store:
                here[i.a[0].v] = True  # (a slot that live_values' stored has: its contents)
            for n in i.r:
                here[tmpname(n)] = True
        live_at[b.label] = uses
        defined[b.label] = here
        # (the targets themselves where each is a block, as in IR that verifies: only read, #1644)
        ts = flow_targets(fn, b)
        known = True
        for t in ts:
            known = known and t in blocks
        targets.append(ts if known else [t for t in ts if t in blocks])
    changed = True
    while changed:
        changed = False
        for bn in range(len(fn.blocks) - 1, -1, -1):
            b = fn.blocks[bn]
            live = live_at[b.label]
            here = defined[b.label]
            for target in targets[bn]:
                code = fn.blocks[blocks[target]].code
                incoming = live_at[target]
                if len(code) > 0 and code[0].op == "phi":
                    # (the phis take their operands together: every read phi's result goes
                    # before any operand is added, #2274)
                    incoming = dict(incoming)
                    taken: list[Ins] = []
                    for i in code:
                        if i.op != "phi":
                            break
                        r = tmpname(i.r[0])
                        if r in incoming:
                            del incoming[r]
                            taken.append(i)
                    for i in taken:
                        if b.label in i.b:
                            v = i.a[i.b.index(b.label)].v
                            if v.startswith("%"):
                                incoming[v] = True
                # (a block that loops to itself without phis reads its own values here, all of
                # which it already has, so nothing is added to the values being read; a slot's
                # contents are the block's own only past its store, which an op that raises
                # into the landing block may come before)
                held = target == b.handler
                for v in incoming:
                    if (v not in here or (held and v in stored)) and v not in live:
                        live[v] = True
                        changed = True
    return live_at


def forward_fixpoint(self) -> dict[str, UnionState]:
    # Run the analysis self over its function (self.fn, with self.blocks its labels' positions)
    # from the entry block until no block's starting facts change, then let it report. Its facts
    # are UnionStates over self.base and self.full. For each block taken from the worklist,
    # self.flow(block, facts, targets, edges) changes a copy of the block's starting facts as
    # its ops do and appends each edge that leaves it: a target label and the facts on that
    # edge, which are the edge's own (the last edge's may be that copy itself), so that
    # self.edge(facts, source, target) may change them in place. An edge whose facts are dead
    # (not live), or whose target is no block, is dropped; edge gives the others' facts at the
    # target's start, which join what other edges brought there. A block whose starting facts changed is queued
    # again, once. Blocks are taken first in, first out, so the visits and their order depend
    # on the function alone. Only then does self.transfer(facts, op, label, True) see each
    # reached block's ops with its final facts: reporting on a first visit would miss a later
    # unsafe join or loop back edge. It returns each reached block's starting facts
    starts: dict[str, UnionState] = {"entry": UnionState(self.base, self.full)}
    pending: list[str] = ["entry"]
    queued: dict[str, bool] = {"entry": True}
    head = 0
    # (each visit's edges, in two lists that every visit empties and fills again, #1644)
    targets: list[str] = []
    edges: list[UnionState] = []
    while head < len(pending):
        label = pending[head]
        head += 1
        queued[label] = False
        s = starts[label].clone()
        self.visits += 1
        if len(targets) > 0:
            targets.clear()
            edges.clear()
        self.flow(self.fn.blocks[self.blocks[label]], s, targets, edges)
        for j in range(len(targets)):
            target = targets[j]
            if not edges[j].live or target not in self.blocks:
                continue
            state = self.edge(edges[j], label, target)
            merged = union_join(starts[target], state) if target in starts else state
            if target not in starts or not merged.same(starts[target]):
                starts[target] = merged
                if target not in queued or not queued[target]:
                    pending.append(target)
                    queued[target] = True
    for label in starts:
        s = starts[label].clone()
        for i in self.fn.blocks[self.blocks[label]].code:
            if i.op != "phi":
                self.transfer(s, i, label, True)
    return starts
