"""Controls for the control-flow edges, liveness and worklist that typed-IR proofs share.

The IR here is built by hand and only analyzed; it is never lowered or executed.
"""
from pathlib import Path
import random
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.pystachy_compiler import dynamic_proof, union_proof
from src.pystachy_compiler.dataflow import flow_targets, forward_fixpoint, live_values, live_values_by_block, stored_slots
from src.pystachy_compiler.dynamic_proof import DynamicProof, DynTypes
from src.pystachy_compiler.ir import Blk, FnInfo, IFn, Ins, Val, slot_register, tmpname
from src.pystachy_compiler.syntax import Node
from src.pystachy_compiler.union_proof import UnionProof

U = "union[int,float]"


class Fn:
    """A function of named blocks; op() gives each result the next number."""

    def __init__(self, ptypes=("bool", "int", "int")):
        f = FnInfo("f", "@f", Node("def", "f", 1), "")
        f.ptypes = list(ptypes)
        f.params = ["p" + str(i) for i in range(len(f.ptypes))]
        self.fn = IFn(f)
        self.fn.ps = list(range(len(f.ptypes)))
        self.b = self.fn.blocks[0]

    def block(self, label, handler=""):
        self.b = Blk(label)
        self.b.handler = handler
        self.fn.blocks.append(self.b)

    def op(self, op, t="", s="", a=(), b=(), results=0, x=""):
        i = Ins(op, t, s)
        i.x = x
        i.a = [Val(*v) for v in a]
        i.b = list(b)
        i.r = list(range(self.fn.n + 1, self.fn.n + results + 1))
        self.fn.n += results
        self.b.code.append(i)
        return "%t" + str(i.r[-1]) if i.r else ""

    def slot(self, name, t="int"):
        i = Ins("slot", t, name)
        self.fn.n += 1
        i.r = [self.fn.n]
        self.fn.slots.append(i)
        return slot_register(i)

    def load(self, slot, t="int"):
        return self.op("mem.load", t, a=[(slot, "&" + t)], results=1)

    def store(self, slot, v, t="int"):
        self.op("mem.store", a=[(slot, "&" + t), (v, t)])

    def positions(self):
        return {b.label: j for j, b in enumerate(self.fn.blocks)}


def diamond():
    # entry -> left | right -> join, whose phi takes a different value on each edge
    c = Fn()
    x = c.op("scalar.bin", "int", "add", [("%a1", "int"), ("1", "int")], results=1)
    y = c.op("scalar.bin", "int", "add", [("%a2", "int"), ("2", "int")], results=1)
    c.op("cbr", a=[("%a0", "bool")], b=["left", "right"])
    c.block("left")
    c.op("br", b=["join"])
    c.block("right")
    c.op("br", b=["join"])
    c.block("join")
    p = c.op("phi", "int", a=[(x, "int"), (y, "int")], b=["left", "right"], results=1)
    c.op("ret", a=[(p, "int")])
    return c, x, y, p


class Targets(unittest.TestCase):
    def test_terminator_labels_in_order(self):
        c = Fn()
        c.op("cbr", a=[("%a0", "bool")], b=["yes", "no"])
        self.assertEqual(flow_targets(c.fn, c.b), ["yes", "no"])

    def test_return_has_none(self):
        c = Fn()
        c.op("ret.none")
        self.assertEqual(flow_targets(c.fn, c.b), [])

    def test_handler_follows_the_terminator(self):
        c = Fn()
        c.block("body", handler="landing")
        c.op("br", b=["after"])
        self.assertEqual(flow_targets(c.fn, c.b), ["after", "landing"])

    def test_check_adds_its_cold_block_by_message_or_key(self):
        c = Fn()
        c.fn.cold = {"IndexError: list index out of range": "cold1", "handler|IndexError": "cold2"}
        c.op("check", s="IndexError: list index out of range", a=[("%a0", "bool")], b=["next"])
        self.assertEqual(flow_targets(c.fn, c.b), ["next", "cold1"])
        c.block("covered", handler="landing")
        c.op("check", s="IndexError: list index out of range", x="handler|IndexError", a=[("%a0", "bool")], b=["next"])
        self.assertEqual(flow_targets(c.fn, c.b), ["next", "landing", "cold2"])

    def test_check_without_a_cold_block_keeps_its_fallthrough(self):
        c = Fn()
        c.op("check", s="ValueError: none", a=[("%a0", "bool")], b=["next"])
        self.assertEqual(flow_targets(c.fn, c.b), ["next"])

    def test_invoke_gives_its_normal_and_unwind_edges(self):
        c = Fn()
        c.op("call", "None", "@g", b=["next", "landing"])
        self.assertEqual(flow_targets(c.fn, c.b), ["next", "landing"])


def sets(live):
    """live_values's bit sets as each block's table of the values it may still read."""
    return {label: {v: True for v in at.index if at.has(v)} for label, at in live.items()}


class Liveness(unittest.TestCase):
    def test_phi_operand_is_live_on_its_own_edge_only(self):
        c, x, y, p = diamond()
        live = sets(live_values(c.fn, c.positions()))
        self.assertEqual(live["entry"], {"%a0": True, "%a1": True, "%a2": True})
        self.assertEqual(live["left"], {x: True})
        self.assertEqual(live["right"], {y: True})
        # (facts are kept from after the join's phi, which the return then reads)
        self.assertEqual(live["join"], {p: True})

    def test_loop_carries_values_around_its_back_edge(self):
        c = Fn()
        step = c.op("scalar.bin", "int", "add", [("%a1", "int"), ("1", "int")], results=1)
        c.op("br", b=["head"])
        c.block("head")
        i = c.op("phi", "int", a=[("0", "int"), ("%t9", "int")], b=["entry", "body"], results=1)
        more = c.op("num.cmp", "bool", "<", [(i, "int"), ("%a2", "int")], results=1)
        c.op("cbr", a=[(more, "bool")], b=["body", "done"])
        c.block("body")
        c.fn.n = 8
        nxt = c.op("scalar.bin", "int", "add", [(i, "int"), (step, "int")], results=1)
        self.assertEqual(nxt, "%t9")
        c.op("br", b=["head"])
        c.block("done")
        c.op("ret", a=[(i, "int")])
        live = sets(live_values(c.fn, c.positions()))
        # step and the bound are read in the loop on every later iteration
        self.assertEqual(live["head"], {i: True, step: True, "%a2": True})
        self.assertEqual(live["body"], {i: True, step: True, "%a2": True})
        self.assertEqual(live["done"], {i: True})
        self.assertEqual(live["entry"], {"%a1": True, "%a2": True})

    def phis_that_take_one_another(self, n):
        # (a loop whose head has n phis, each taking the next one's result on the back edge, the
        # last the first's: n = 2 is a swap, 3 a shift; the head reads them all)
        c = Fn()
        c.op("br", b=["head"])
        c.block("head")
        phis = [c.op("phi", "int", a=[(str(k), "int"), ("%t" + str(k + 2 if k + 1 < n else 1), "int")], b=["entry", "body"], results=1) for k in range(n)]
        total = phis[0]
        for p in phis[1:]:
            total = c.op("scalar.bin", "int", "add", [(total, "int"), (p, "int")], results=1)
        more = c.op("num.cmp", "bool", "<", [(total, "int"), ("%a1", "int")], results=1)
        c.op("cbr", a=[(more, "bool")], b=["body", "done"])
        c.block("body")
        c.op("br", b=["head"])
        c.block("done")
        c.op("ret", a=[(phis[0], "int")])
        self.assertEqual(phis, ["%t" + str(k + 1) for k in range(n)])
        return c, phis

    def test_phis_take_their_operands_together(self):
        # (a block's phis read their operands on an edge before any of them has its value: where
        # one phi's operand is another's result, each is read on the back edge. Read one phi after
        # another, a later phi took back the read that an earlier one had made, #2274)
        for n in (2, 3):
            c, phis = self.phis_that_take_one_another(n)
            want = {p: True for p in phis}
            want["%a1"] = True
            self.assertEqual(sets(live_values(c.fn, c.positions()))["body"], want, n)
            self.assertEqual(live_values_by_block(c.fn, c.positions(), stored_slots(c.fn))["body"], want, n)
            self.assertEqual(values_read(c, phis + ["%a1"])["body"], want, n)

    def test_handler_and_cold_edges_keep_their_reads_live(self):
        c = Fn()
        c.fn.cold = {"E: m": "cold"}
        c.op("br", b=["body"])
        c.block("body", handler="landing")
        c.op("check", s="E: m", a=[("%a0", "bool")], b=["after"])
        c.block("after")
        c.op("ret.none")
        c.block("landing")
        c.op("ret", a=[("%a1", "int")])
        c.block("cold")
        c.op("ret", a=[("%a2", "int")])
        live = sets(live_values(c.fn, c.positions()))
        self.assertEqual(live["body"], {"%a0": True, "%a1": True, "%a2": True})
        self.assertEqual(live["after"], {})

    def test_value_defined_before_its_use_in_a_block_is_not_live_in(self):
        c = Fn()
        v = c.op("scalar.bin", "int", "add", [("%a1", "int"), ("1", "int")], results=1)
        c.op("ret", a=[(v, "int")])
        self.assertEqual(sets(live_values(c.fn, c.positions())), {"entry": {"%a1": True}})

    def test_one_table_of_definitions_reads_as_each_blocks_own(self):
        # (live_values finds which block defines each value in one table, #1644; a value that two
        # blocks define, which SSA has none of, falls back to each block's own table)
        def loop():
            c = Fn()
            step = c.op("scalar.bin", "int", "add", [("%a1", "int"), ("1", "int")], results=1)
            c.op("br", b=["head"])
            c.block("head")
            i = c.op("phi", "int", a=[("0", "int"), ("%t9", "int")], b=["entry", "body"], results=1)
            more = c.op("num.cmp", "bool", "<", [(i, "int"), ("%a2", "int")], results=1)
            c.op("cbr", a=[(more, "bool")], b=["body", "done"])
            c.block("body")
            c.fn.n = 8
            c.op("scalar.bin", "int", "add", [(i, "int"), (step, "int")], results=1)
            c.op("br", b=["head"])
            c.block("done")
            c.op("ret", a=[(i, "int")])
            return c
        for c in (diamond()[0], loop()):
            self.assertEqual(sets(live_values(c.fn, c.positions())), live_values_by_block(c.fn, c.positions(), stored_slots(c.fn)))
        twice = loop()
        twice.fn.blocks[3].code[0].r = [9]  # (done defines %t9 too)
        self.assertEqual(sets(live_values(twice.fn, twice.positions())), live_values_by_block(twice.fn, twice.positions(), stored_slots(twice.fn)))
        self.assertNotIn("%t9", sets(live_values(twice.fn, twice.positions()))["done"])

    def test_values_past_one_word_of_bits_keep_their_own_bits(self):
        # (32 values to a word: values numbered past the first word, and blocks after the first,
        # read their own bits, #1644)
        c = Fn()
        made = [c.op("scalar.bin", "int", "add", [("%a1", "int"), (str(k), "int")], results=1) for k in range(120)]
        c.op("br", b=["next"])
        c.block("next")
        for v in made[::3]:
            c.op("scalar.bin", "int", "add", [(v, "int"), ("1", "int")], results=1)
        c.op("ret.none")
        live = live_values(c.fn, c.positions())
        self.assertEqual(sets(live), live_values_by_block(c.fn, c.positions(), stored_slots(c.fn)))
        self.assertEqual(sorted(sets(live)["next"]), sorted(made[::3]))
        self.assertGreater(len(live["next"].index), 32)
        self.assertEqual(sets(live)["entry"], {"%a1": True})

    def test_label_of_no_block_is_skipped(self):
        c = Fn()
        c.op("br", b=["missing"])
        self.assertEqual(sets(live_values(c.fn, c.positions())), {"entry": {}})

    def test_a_value_that_only_its_own_block_reads_has_no_bit(self):
        # (a long function of straight-line code: each block makes ten values that it reads
        # itself and one that the next block reads. Only the last, a parameter and the phi's
        # values are ever read from a block's start, and only they are numbered: a bit for each
        # value in each block made the table 11 times as wide)
        c = Fn()
        carried = "%a1"
        for k in range(200):
            v = carried
            for _ in range(10):
                v = c.op("scalar.bin", "int", "add", [(v, "int"), ("1", "int")], results=1)
            carried = c.op("scalar.bin", "int", "add", [(v, "int"), (carried, "int")], results=1)
            c.op("cbr", a=[("%a0", "bool")], b=[f"b{k}", "out"])
            c.block(f"b{k}")
        c.op("br", b=["out"])
        c.block("out")
        unread = c.op("phi", "int", a=[("%a2", "int")] * 201, b=["entry"] + [f"b{k}" for k in range(200)], results=1)
        c.op("ret.none")
        live = live_values(c.fn, c.positions())
        self.assertEqual(sets(live), live_values_by_block(c.fn, c.positions(), stored_slots(c.fn)))
        at = live["b7"]
        self.assertEqual(len(at.index), 202)
        self.assertEqual(len(at.words), 202 * 7)
        self.assertEqual(sorted(sets(live)["b7"]), ["%a0", "%t88"])
        # (a value without a bit is read from no block's start; nor is a phi that nothing reads,
        # or what it would take)
        self.assertFalse(at.has("%t87"))
        self.assertFalse(live["out"].has(unread))
        self.assertFalse(at.has("%a2"))

    def test_liveness_is_each_blocks_table_for_any_blocks_and_reads(self):
        # (random functions: blocks that read values before, after and without their definitions,
        # phis that take and are taken, loops, handlers and blocks that nothing reaches. The last
        # 60 have 20 to 40 blocks, whose values take several words of bits: an edge is followed
        # by the words of its target that hold a bit and those its phis' operands are in, which
        # must be every word that the edge reads something from)
        rng = random.Random(11)
        compared = 0
        words = 0
        for case in range(360):
            n = rng.randrange(1, 9) if case < 300 else rng.randrange(20, 41)
            labels = ["entry"] + [f"b{k}" for k in range(1, n)]
            ends = []
            preds = {label: [] for label in labels}
            for label in labels:
                kind = rng.randrange(4)
                targets = [] if kind == 0 else [rng.choice(labels) for _ in range(1 if kind == 1 else 2)]
                ends.append(targets)
                for t in targets:
                    if label not in preds[t]:
                        preds[t].append(label)
            # (each op makes one value, numbered in the order the ops are added: a read may name
            # a value that a later op makes)
            shape = [(rng.randrange(3) if len(preds[label]) > 0 else 0, rng.randrange(5)) for label in labels]
            total = sum(phis + ops for phis, ops in shape)
            names = ["%a0", "%a1", "%a2"] + [f"%t{k + 1}" for k in range(total)]
            c = Fn()
            for k, label in enumerate(labels):
                if k > 0:
                    c.block(label, handler=rng.choice(labels) if rng.randrange(6) == 0 else "")
                phis, ops = shape[k]
                for _ in range(phis):
                    c.op("phi", "int", a=[(rng.choice(names + ["1"]), "int") for _ in preds[label]], b=list(preds[label]), results=1)
                for _ in range(ops):
                    c.op("scalar.bin", "int", "add", [(rng.choice(names), "int"), (rng.choice(names + ["1"]), "int")], results=1)
                if len(ends[k]) == 0:
                    c.op("ret.none")
                elif len(ends[k]) == 1:
                    c.op("br", b=ends[k])
                else:
                    c.op("cbr", a=[(rng.choice(names), "bool")], b=ends[k])
            live = live_values(c.fn, c.positions())
            tables = live_values_by_block(c.fn, c.positions(), stored_slots(c.fn))
            self.assertEqual(sets(live), tables, case)
            for label in labels:
                for v in names:
                    self.assertEqual(live[label].has(v), v in tables[label], (case, label, v))
                    compared += 1
            words = max(words, (len(live["entry"].index) + 31) >> 5)
        self.assertGreater(compared, 20000)
        self.assertGreater(words, 2)

    def test_liveness_is_a_search_of_the_paths(self):
        # (random functions as above, whose phis mostly take the results of their own block's
        # phis, earlier and later ones, on edges that loop: both tables must say what a search of
        # the paths finds, value_is_read; the phis of one block take their operands together, #2274)
        rng = random.Random(23)
        compared = 0
        named = 0
        for case in range(400):
            n = rng.randrange(1, 8) if case < 340 else rng.randrange(16, 30)
            labels = ["entry"] + [f"b{k}" for k in range(1, n)]
            ends = []
            preds = {label: [] for label in labels}
            for label in labels:
                kind = rng.randrange(4)
                targets = [] if kind == 0 else [rng.choice(labels) for _ in range(1 if kind == 1 else 2)]
                ends.append(targets)
                for t in targets:
                    if label not in preds[t]:
                        preds[t].append(label)
            shape = [(rng.randrange(1, 4) if len(preds[label]) > 0 else 0, rng.randrange(4)) for label in labels]
            total = sum(phis + ops for phis, ops in shape)
            names = ["%a0", "%a1", "%a2"] + [f"%t{k + 1}" for k in range(total)]
            c = Fn()
            first = 1
            for k, label in enumerate(labels):
                if k > 0:
                    c.block(label, handler=rng.choice(labels) if rng.randrange(8) == 0 else "")
                phis, ops = shape[k]
                own = [f"%t{first + j}" for j in range(phis)]
                for _ in range(phis):
                    args = []
                    for _ in preds[label]:
                        if rng.randrange(3) > 0:
                            args.append((rng.choice(own), "int"))
                            named += 1
                        else:
                            args.append((rng.choice(names + ["1"]), "int"))
                    c.op("phi", "int", a=args, b=list(preds[label]), results=1)
                for _ in range(ops):
                    c.op("scalar.bin", "int", "add", [(rng.choice(own + names), "int"), (rng.choice(names + ["1"]), "int")], results=1)
                first += phis + ops
                if len(ends[k]) == 0:
                    c.op("ret", a=[(rng.choice(own + names), "int")])
                elif len(ends[k]) == 1:
                    c.op("br", b=ends[k])
                else:
                    c.op("cbr", a=[(rng.choice(names), "bool")], b=ends[k])
            live = sets(live_values(c.fn, c.positions()))
            tables = live_values_by_block(c.fn, c.positions(), stored_slots(c.fn))
            found = values_read(c, names)
            for label in labels:
                self.assertEqual(live[label], found[label], (case, label))
                self.assertEqual(tables[label], found[label], (case, label))
                compared += len(names)
        self.assertGreater(compared, 20000)
        self.assertGreater(named, 2000)


def value_is_read(c, v, label, taken):
    """Does a path from block label, past its phis, read value v before an op defines it? A search
    of the paths, as live_values says of a value: on an edge into a block, its phis that are read
    (taken: their results and blocks) read their operands for that edge, all of them before any
    has its value; then they define their results. A phi that nothing reads reads nothing. An edge
    to a block's landing block finds what the block defines as defined, as live_values takes it
    (a value, unlike a slot's contents, is read only where its op has run)."""
    at = c.positions()
    seen = set()
    work = [(label, "")]
    while work:
        name, frm = work.pop()
        b = c.fn.blocks[at[name]]
        phis = []
        for i in b.code:
            if i.op != "phi":
                break
            phis.append(i)
        if frm != "":
            if any(frm in i.b and i.a[i.b.index(frm)].v == v and (tmpname(i.r[0]), name) in taken for i in phis):
                return True
            if any(tmpname(i.r[0]) == v for i in phis):
                continue
        if name in seen:
            continue
        seen.add(name)
        defined = False
        for i in b.code[len(phis):]:
            if any(a.v == v for a in i.a):
                return True
            if any(tmpname(n) == v for n in i.r):
                defined = True
                break
        if not defined:
            work.extend((t, name) for t in flow_targets(c.fn, b) if t in at)
    return False


def values_read(c, names):
    """Each block's values that a path from it may read (value_is_read), with the phis that are
    read found as the least solution: none at first, then each whose result a path from its block
    reads, until that holds no more of them."""
    taken = set()
    while True:
        now = set()
        for b in c.fn.blocks:
            for i in b.code:
                if i.op != "phi":
                    break
                if value_is_read(c, tmpname(i.r[0]), b.label, taken):
                    now.add((tmpname(i.r[0]), b.label))
        if now == taken:
            break
        taken = now
    return {b.label: {v: True for v in names if value_is_read(c, v, b.label, taken)} for b in c.fn.blocks}


def slot_is_read(c, slot, label):
    """Does a path from the start of block label load slot before it stores it? A search of the
    paths, as live_values says of a slot that only its loads and stores name: an op of a block
    may raise into the block's landing block before any store of the block."""
    at = c.positions()
    seen = set()
    work = [label]
    while work:
        b = c.fn.blocks[at[work.pop()]]
        if b.label in seen:
            continue
        seen.add(b.label)
        if b.handler in at:
            work.append(b.handler)
        stored = False
        for i in b.code:
            if i.op == "mem.load" and i.a[0].v == slot:
                return True
            if i.op == "mem.store" and i.a[0].v == slot:
                stored = True
                break
        if not stored:
            work.extend(t for t in flow_targets(c.fn, b) if t in at)
    return False


def address_is_named(c, slot, label):
    """Does a path from the start of block label reach an op that names slot?"""
    at = c.positions()
    seen = set()
    work = [label]
    while work:
        b = c.fn.blocks[at[work.pop()]]
        if b.label in seen:
            continue
        seen.add(b.label)
        if any(a.v == slot for i in b.code for a in i.a):
            return True
        work.extend(t for t in flow_targets(c.fn, b) if t in at)
    return False


class SlotContents(unittest.TestCase):
    """A slot that only its loads and stores name is read where a load may still read what it
    holds (#2264): the proofs' facts of it say what it holds."""

    def loop(self):
        # entry stores kept and seen; each turn of the loop stores local and loads it, loads seen
        # and stores it; the block after the loop loads kept
        c = Fn()
        kept, seen, local = c.slot("kept"), c.slot("seen"), c.slot("local")
        c.store(kept, "%a1")
        c.store(seen, "%a2")
        c.op("br", b=["head"])
        c.block("head")
        c.op("cbr", a=[("%a0", "bool")], b=["body", "done"])
        c.block("body")
        c.store(local, "%a1")
        v = c.load(local)
        w = c.load(seen)
        c.store(seen, v)
        c.op("scalar.bin", "int", "add", [(v, "int"), (w, "int")], results=1)
        c.op("br", b=["head"])
        c.block("done")
        c.op("ret", a=[(c.load(kept), "int")])
        return c, kept, seen, local

    def test_a_slot_is_read_where_a_load_may_come_before_the_next_store(self):
        c, kept, seen, local = self.loop()
        live = sets(live_values(c.fn, c.positions()))
        # (local is stored before each load of it: no block reads what it held at its start;
        # seen is loaded in the next turn, and kept after the loop)
        self.assertEqual(live["entry"], {"%a0": True, "%a1": True, "%a2": True})
        self.assertEqual(live["head"], {"%a0": True, "%a1": True, kept: True, seen: True})
        self.assertEqual(live["body"], {"%a0": True, "%a1": True, kept: True, seen: True})
        self.assertEqual(live["done"], {kept: True})
        self.assertEqual(live, live_values_by_block(c.fn, c.positions(), stored_slots(c.fn)))
        self.assertEqual(stored_slots(c.fn), {kept: True, seen: True, local: True})

    def test_a_slot_that_another_op_names_is_read_wherever_it_is_named(self):
        # (its address may be read anywhere: by a machine load, a call or a phi)
        for op in ("mach.load", "call", "phi"):
            with self.subTest(op=op):
                c, kept, seen, local = self.loop()
                c.block("after")
                if op == "phi":
                    c.op("phi", "%ptr", a=[(local, "%ptr")], b=["nowhere"], results=1)
                else:
                    c.op(op, "int", a=[("%a1", "int"), (local, "%ptr")] if op == "call" else [(local, "%ptr")], results=1)
                c.op("ret.none")
                live = sets(live_values(c.fn, c.positions()))
                self.assertEqual(stored_slots(c.fn), {kept: True, seen: True})
                self.assertEqual(live["head"], {"%a0": True, "%a1": True, kept: True, seen: True, local: True})
                self.assertEqual(live["body"], {"%a0": True, "%a1": True, kept: True, seen: True, local: True})
                self.assertEqual(live, live_values_by_block(c.fn, c.positions(), stored_slots(c.fn)))

    def test_a_blocks_store_keeps_nothing_from_its_landing_block(self):
        # (body's first op may raise before its store: the landing block then loads what the slot
        # held at body's start. Without a landing block nothing reads that. The same holds of a
        # slot whose bit is past the first word of bits, after 40 slots that every block reads,
        # and where the landing block starts with a phi)
        for handler in ("landing", ""):
            for pad in (0, 40):
                for phi in (False, True):
                    with self.subTest(handler=handler, pad=pad, phi=phi):
                        c = Fn()
                        others = [c.slot(f"p{k}") for k in range(pad)]
                        s = c.slot("s")
                        for o in others:
                            c.store(o, "%a1")
                        c.store(s, "%a1")
                        c.op("br", b=["body"])
                        c.block("body", handler=handler)
                        c.op("call", "int", "@g", a=[("%a1", "int")], results=1)
                        c.store(s, "%a2")
                        c.op("br", b=["after"])
                        c.block("after")
                        for o in others:
                            c.load(o)
                        c.op("ret", a=[(c.load(s), "int")])
                        c.block("landing")
                        if phi:
                            c.op("phi", "int", a=[("%a1", "int")], b=["body"], results=1)
                        for o in others:
                            c.load(o)
                        c.op("ret", a=[(c.load(s), "int")])
                        table = live_values(c.fn, c.positions())
                        live = sets(table)
                        self.assertEqual(table["entry"].index[s] >= 32, pad > 0)
                        self.assertEqual(s in live["body"], handler != "")
                        self.assertEqual(live["after"], dict.fromkeys([s] + others, True))
                        self.assertEqual({v for v in live["landing"] if v != "%a1"}, set([s] + others))
                        self.assertEqual(live, live_values_by_block(c.fn, c.positions(), stored_slots(c.fn)))

    def test_slots_past_one_word_of_bits_keep_their_own_bits(self):
        # (each of 100 slots is stored in entry; the next block stores every third again, and the
        # last block loads them all)
        c = Fn()
        slots = [c.slot(f"s{k}") for k in range(100)]
        for s in slots:
            c.store(s, "%a1")
        c.op("br", b=["next"])
        c.block("next")
        for s in slots[::3]:
            c.store(s, "%a2")
        c.op("br", b=["last"])
        c.block("last")
        for s in slots:
            c.load(s)
        c.op("ret.none")
        live = sets(live_values(c.fn, c.positions()))
        self.assertEqual(sorted(live["last"]), sorted(slots))
        self.assertEqual(sorted(live["next"]), sorted(set(slots) - set(slots[::3]) | {"%a2"}))
        self.assertEqual(live["entry"], {"%a1": True, "%a2": True})
        self.assertEqual(live, live_values_by_block(c.fn, c.positions(), stored_slots(c.fn)))

    def test_slots_are_read_as_a_search_of_the_paths_finds(self):
        # (random functions of loads and stores of slots, some named by another op too, with
        # loops, landing blocks, phis and blocks that nothing reaches; every fourth has 33 to 70
        # slots, whose bits take more than one word)
        rng = random.Random(2264)
        compared = [0, 0, 0]
        landed = [0, 0]
        for case in range(400):
            wide = case % 4 == 3
            n = rng.randrange(1, 9)
            labels = ["entry"] + [f"b{k}" for k in range(1, n)]
            c = Fn()
            slots = [c.slot(f"s{k}") for k in range(rng.randrange(33, 71) if wide else rng.randrange(1, 5))]
            values = ["%a1", "%a2"]
            for k, label in enumerate(labels):
                if k > 0:
                    c.block(label, handler=rng.choice(labels) if rng.randrange(4) == 0 else "")
                    if rng.randrange(3) == 0:
                        values.append(c.op("phi", "int", a=[(rng.choice(values), "int")], b=[rng.choice(labels)], results=1))
                for _ in range(rng.randrange(40 if wide else 5)):
                    kind = rng.randrange(8)
                    if kind < 3:
                        values.append(c.load(rng.choice(slots)))
                    elif kind < 6:
                        c.store(rng.choice(slots), rng.choice(values))
                    elif kind == 6 and rng.randrange(3) == 0:
                        c.op("call", "int", "@g", a=[(rng.choice(slots), "%ptr")], results=1)
                    else:
                        values.append(c.op("scalar.bin", "int", "add", [(rng.choice(values), "int"), ("1", "int")], results=1))
                kind = rng.randrange(4)
                if kind == 0:
                    c.op("ret.none")
                elif kind == 1:
                    c.op("br", b=[rng.choice(labels)])
                else:
                    c.op("cbr", a=[("%a0", "bool")], b=[rng.choice(labels), rng.choice(labels)])
            live = live_values(c.fn, c.positions())
            tables = live_values_by_block(c.fn, c.positions(), stored_slots(c.fn))
            self.assertEqual(sets(live), tables, case)
            stored = stored_slots(c.fn)
            at = c.positions()
            for label in labels:
                b = c.fn.blocks[at[label]]
                for s in slots:
                    named = any(a.v == s for b2 in c.fn.blocks for i in b2.code for a in i.a)
                    expected = slot_is_read(c, s, label) if s in stored else address_is_named(c, s, label)
                    self.assertEqual(live[label].has(s), expected, (case, label, s))
                    compared[0 if not named else 1 if s in stored else 2] += 1
                    # (a slot that its block stores first and that only the landing block still
                    # reads: by the bit's word, the first or a later one)
                    if expected and s in stored and b.handler in at and live["entry"].index.get(s, -1) >= 0:
                        first = next((i.op for i in b.code if i.op in ("mem.load", "mem.store") and i.a[0].v == s), "")
                        if first == "mem.store":
                            landed[live["entry"].index[s] >= 32] += 1
        # (slots that nothing names, that only loads and stores name, and that another op names)
        self.assertGreater(compared[1], 3000)
        self.assertGreater(compared[2], 300)
        self.assertGreater(landed[0], 20)
        self.assertGreater(landed[1], 20)


class Recorder:
    """An analysis whose facts are one key, K: which blocks narrow or forget it is given."""

    def __init__(self, c, narrow=(), forget=(), dead=()):
        self.fn = c.fn
        self.blocks = c.positions()
        self.base = {}
        self.full = ["?", "x"]
        self.visits = 0
        self.narrowing = set(narrow)
        self.forgetting = set(forget)
        self.dead = set(dead)
        self.log = []

    def flow(self, b, s, targets, edges):
        self.log.append(("flow", b.label, s.dom("K")))
        if b.label in self.narrowing:
            s.narrow("K", ["x"])
        if b.label in self.forgetting:
            s.forget("K")
        for target in flow_targets(self.fn, b):
            edge = s.clone()
            if (b.label, target) in self.dead:
                edge.live = False
            targets.append(target)
            edges.append(edge)

    def edge(self, s, source, target):
        self.log.append(("edge", source, target))
        return s.clone()

    def transfer(self, s, i, label, checking):
        self.log.append(("check" if checking else "transfer", label, i.op, s.dom("K")))


class Worklist(unittest.TestCase):
    def flows(self, r):
        return [entry[1] for entry in r.log if entry[0] == "flow"]

    def test_diamond_visits_each_block_once_first_in_first_out(self):
        c, _, _, _ = diamond()
        r = Recorder(c)
        forward_fixpoint(r)
        self.assertEqual(self.flows(r), ["entry", "left", "right", "join"])
        self.assertEqual(r.visits, 4)
        self.assertEqual([e for e in r.log if e[0] == "edge"],
                         [("edge", "entry", "left"), ("edge", "entry", "right"), ("edge", "left", "join"), ("edge", "right", "join")])

    def test_join_takes_the_union_of_its_edges(self):
        c, _, _, _ = diamond()
        r = Recorder(c, narrow=["left"])
        forward_fixpoint(r)
        # left proved K is x; right did not, and its edge reaches the queued join before the visit
        self.assertEqual([e for e in r.log if e[0] == "flow" and e[1] == "join"], [("flow", "join", ["?", "x"])])

    def test_changed_starting_facts_queue_a_block_again(self):
        # entry (K: x) -> head -> body (forgets K) -> head, and head -> done
        c = Fn()
        c.op("br", b=["head"])
        c.block("head")
        c.op("cbr", a=[("%a0", "bool")], b=["body", "done"])
        c.block("body")
        c.op("br", b=["head"])
        c.block("done")
        c.op("ret.none")
        r = Recorder(c, narrow=["entry"], forget=["body"])
        forward_fixpoint(r)
        self.assertEqual(self.flows(r), ["entry", "head", "body", "done", "head", "body", "done"])
        self.assertEqual(r.visits, 7)
        # the report sees only the stable facts: the back edge's wider K at the loop head
        self.assertEqual([e for e in r.log if e[0] == "check"],
                         [("check", "entry", "br", ["?", "x"]), ("check", "head", "cbr", ["?", "x"]),
                          ("check", "body", "br", ["?", "x"]), ("check", "done", "ret.none", ["?", "x"])])

    def test_no_report_runs_before_the_last_visit(self):
        c, _, _, _ = diamond()
        r = Recorder(c)
        forward_fixpoint(r)
        kinds = [e[0] for e in r.log if e[0] in ("flow", "check")]
        # (one report for each op that is no phi: three in entry, one in each other block)
        self.assertEqual(kinds, ["flow"] * 4 + ["check"] * 6)

    def test_dead_edge_and_missing_target_reach_nothing(self):
        c = Fn()
        c.op("cbr", a=[("%a0", "bool")], b=["never", "missing"])
        c.block("never")
        c.op("ret.none")
        r = Recorder(c, dead=[("entry", "never")])
        forward_fixpoint(r)
        self.assertEqual(self.flows(r), ["entry"])
        self.assertEqual([e for e in r.log if e[0] == "edge"], [])
        self.assertEqual([e[1] for e in r.log if e[0] == "check"], ["entry"])

    def test_phis_are_left_to_the_edge(self):
        c, _, _, _ = diamond()
        r = Recorder(c)
        forward_fixpoint(r)
        self.assertNotIn("phi", [e[2] for e in r.log if e[0] == "check"])


class Proofs(unittest.TestCase):
    def union_guard(self):
        # if the box holds an int, read its payload; else return
        c = Fn(ptypes=(U,))
        tag = c.op("union.tag", "int", a=[("%a0", U)], results=1)
        hit = c.op("num.cmp", "bool", "==", [(tag, "int"), ("1", "int")], results=1)
        c.op("cbr", a=[(hit, "bool")], b=["read", "skip"])
        c.block("read")
        c.op("union.payload", "%slot", "int", [("%a0", U)], results=2)
        c.op("br", b=["skip"])
        c.block("skip")
        c.op("ret.none")
        return c

    def test_union_proof_uses_the_shared_liveness_and_worklist(self):
        c = self.union_guard()
        proof = UnionProof(c.fn, {"int": 1, "float": 2})
        self.assertEqual(sets(proof.livevalues), sets(live_values(c.fn, proof.blocks)))
        with patch.object(union_proof, "forward_fixpoint") as shared:
            proof.run()
        shared.assert_called_once_with(proof)
        proof.run()
        self.assertEqual((proof.visits, proof.bad), (3, []))

    def test_union_proof_still_rejects_the_unguarded_read(self):
        c = self.union_guard()
        c.fn.blocks[0].code[-1].b = ["read", "read"]
        proof = UnionProof(c.fn, {"int": 1, "float": 2})
        proof.run()
        self.assertEqual(proof.badblocks, ["read"])

    def test_dynamic_proof_uses_the_shared_liveness_and_worklist(self):
        c = Fn(ptypes=("dyn",))
        tag = c.op("dyn.type", "dyntype", a=[("%a0", "dyn")], results=1)
        hit = c.op("ptr.cmp", "bool", "==", [(tag, "dyntype"), ("@pys_dyntype_int", "dyntype")], results=1)
        c.op("cbr", a=[(hit, "bool")], b=["read", "skip"])
        c.block("read")
        c.op("dyn.payload", "%slot", "int", [("%a0", "dyn")], results=2)
        c.op("br", b=["skip"])
        c.block("skip")
        c.op("ret.none")
        proof = DynamicProof(c.fn, DynTypes([], {}, {}))
        self.assertEqual(sets(proof.livevalues), sets(live_values(c.fn, proof.blocks)))
        with patch.object(dynamic_proof, "forward_fixpoint") as shared:
            proof.run()
        shared.assert_called_once_with(proof)
        proof.run()
        self.assertEqual((proof.visits, proof.bad), (3, []))
        c.fn.blocks[0].code[-1].b = ["read", "read"]
        unguarded = DynamicProof(c.fn, DynTypes([], {}, {}))
        unguarded.run()
        self.assertEqual(unguarded.badblocks, ["read"])


if __name__ == "__main__":
    unittest.main()
