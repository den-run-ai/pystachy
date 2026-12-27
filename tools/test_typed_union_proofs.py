"""Guard, mutation and raw-copy controls for closed-union IR proofs.

Malformed IR is checked only; it is never lowered or executed.
"""
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
import os
import random
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler import ircheck, union_proof, union_state
from src.pystachy_compiler.ir import Blk, IFn, Ins, NOLABELS, Val, slot_register
from src.pystachy_compiler.loader import Loader
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.syntax import Node
from src.pystachy_compiler.specs import FXBIT, IROPS, RAWW
from src.pystachy_compiler.dataflow import live_sets
from src.pystachy_compiler.union_state import UnionState, union_join
from src.pystachy_compiler.union_proof import UnionProof, proof_number, simple_union_proof

U = "union[int,float]"
W = "union[int,float,str]"


class Case:
    def __init__(self, name, ptypes=None):
        self.g = Gen()
        for t in ("int", "float", "str"):
            self.g.utag(t)
        f = FnInfo(name, "@" + name, Node("def", name, 1), "")
        f.ptypes = ptypes or [U, U, "&" + U, "%ptr"]
        f.params = ["p" + str(i) for i in range(len(f.ptypes))]
        self.fn = IFn(f)
        self.fn.ps = list(range(len(f.ptypes)))
        self.b = self.fn.blocks[0]

    def block(self, label):
        self.b = Blk(label)
        self.fn.blocks.append(self.b)

    def op(self, op, t="", s="", a=(), b=()):
        i = Ins(op, t, s)
        i.a = [Val(*v) for v in a]
        i.b = list(b)
        n = self.g.nums(i)
        i.r = list(range(self.fn.n + 1, self.fn.n + n + 1))
        self.fn.n += n
        self.b.code.append(i)
        return "%t" + str(i.r[-1]) if i.r else ""

    def guard(self, value="%a0", member="int", pred="==", yes="hit", no="miss", typ=U, machine=False):
        tag = self.op("mach.load" if machine else "union.tag", "int", a=[(value, "%ptr" if machine else typ)])
        cmp = self.op("num.cmp", "bool", pred, [(tag, "int"), (str(self.g.utags[member]), "int")])
        self.op("cbr", a=[(cmp, "bool")], b=[yes, no])

    def payload(self, value="%a0", member="int", typ=U, unpack=None):
        bits = self.op("union.payload", "%slot", member, [(value, typ)])
        self.op("slot.unpack", unpack or member, a=[(bits, "%slot")])

    def ret(self):
        self.op("ret.none")

    def finish_pair(self):
        self.ret()
        self.block("miss")
        self.ret()


def basic(name, mode):
    c = Case(name)
    if mode == "none":
        c.payload()
        c.ret()
        return c
    c.guard(machine=mode == "machine")
    c.block("hit")
    c.payload(value="%a1" if mode == "other" else "%a0",
              member="float" if mode == "wrong" else "int",
              unpack="float" if mode == "unpack" else None)
    c.finish_pair()
    return c


def narrowed_spoof():
    c = Case("narrowed_operand_spoof", [W])
    c.guard(typ=W)
    c.block("hit")
    c.ret()
    c.block("miss")
    # The true static source still permits str, though this operand hides it.
    c.payload(member="float", typ=U)
    c.ret()
    return c


def optional_spoof():
    c = Case("optional_operand_spoof", ["opt[" + U + "]"])
    c.guard()  # Annotation on Val falsely removes nullable source's None.
    c.block("hit")
    c.payload()
    c.finish_pair()
    return c


def pointer_spoof():
    c = Case("narrowed_pointer_operand_spoof", ["&" + W])
    v = c.op("mem.load", U, a=[("%a0", "&" + U)])
    c.guard(v)
    c.block("hit")
    c.ret()
    c.block("miss")
    c.payload(v, member="float")
    c.ret()
    return c


def unknown_producer():
    c = Case("unknown_producer_operand_cannot_prove_type")
    c.guard("%unknown")
    c.block("hit")
    c.ret()
    c.block("miss")
    c.payload("%unknown", member="float")
    c.ret()
    return c


def exclusion():
    c = Case("exclusion_last_arm")
    c.guard()
    c.block("hit")
    c.payload()
    c.ret()
    c.block("miss")
    c.payload(member="float")
    c.ret()
    return c


def joined():
    c = Case("joined_guard_no_longer_singleton")
    c.guard()
    for label in ("hit", "miss"):
        c.block(label)
        c.op("br", b=["join"])
    c.block("join")
    c.payload()
    c.ret()
    return c


def same_successor():
    c = Case("both_guard_edges_same_successor")
    c.guard(yes="join", no="join")
    c.block("join")
    c.payload(member="float")
    c.ret()
    return c


def loop_backedge():
    c = Case("loop_backedge_invalidates_first_entry_fact")
    v = c.op("mem.load", U, a=[("%a2", "&" + U)])
    c.guard(v, yes="loop", no="exit")
    c.block("loop")
    v2 = c.op("mem.load", U, a=[("%a2", "&" + U)])
    c.payload(v2)
    c.op("mem.store", a=[("%a2", "&" + U), ("%a1", U)])
    c.op("cbr", a=[("true", "bool")], b=["loop", "exit"])
    c.block("exit")
    c.ret()
    return c


def cold_failure_path():
    c = Case("check_failure_edge_requires_proof", [U, U, "&" + U, "%ptr", "bool"])
    c.fn.cold["ValueError: proof probe"] = "cold"
    c.op("check", s="ValueError: proof probe", a=[("%a4", "bool")], b=["next"])
    c.block("next")
    c.ret()
    c.block("cold")
    c.payload()
    c.ret()
    return c


def mutated(name, old=False, call=False, untouched=False):
    c = Case(name)
    a = "%a2"
    v = c.op("mem.load", U, a=[(a, "&" + U)])
    c.guard(v)
    c.block("hit")
    if call:
        c.op("icall", "None", a=[("%a3", "%ptr"), (a, "&" + U)])
    elif not untouched:
        c.op("mem.store", a=[(a, "&" + U), ("%a1", U)])
    after = v if old else c.op("mem.load", U, a=[(a, "&" + U)])
    c.payload(after)
    c.finish_pair()
    return c


def exceptional(old=False):
    c = Case("exception_old_box" if old else "exception_reload")
    v = c.op("mem.load", U, a=[("%a2", "&" + U)])
    c.guard(v)
    c.block("hit")
    c.op("icall", "None", a=[("%a3", "%ptr"), ("%a2", "&" + U)], b=["normal", "landing"])
    c.block("normal")
    c.ret()
    c.block("landing")
    c.op("landing", "exc", a=[("%a2", "%addr")], b=["handler"])
    c.block("handler")
    after = v if old else c.op("mem.load", U, a=[("%a2", "&" + U)])
    c.payload(after)
    c.ret()
    c.block("miss")
    c.ret()
    return c


def aliased_store(mode="pointer", old=False):
    name = "alias_" + mode + ("_old_box" if old else "_reload")
    c = Case(name, [U, U, "Box", "Box"] if mode == "field" else [U, U, "&" + U, "&" + U])
    if mode == "field":
        ci = ClassInfo("Box", Node("class", "Box", 1))
        ci.fields = ["value"]
        ci.ftypes = {"value": U}
        c.g.classes["Box"] = ci
        p = c.op("field.addr", "&" + U, a=[("%a2", "Box")])
        q = c.op("field.addr", "&" + U, a=[("%a3", "Box")])
        c.fn.fa[p] = True
        c.fn.fa[q] = True
    else:
        p = "%a2"
        q = "%a3"
        if mode == "gep":
            q = c.op("mach.addr", "%ptr", "%ptr", [(q, "%ptr"), ("0", "int")])
            q = c.op("cast", "&" + U, "bits", [(q, "%ptr")])  # (the machine address, read as the box's)
    v = c.op("mem.load", U, a=[(p, "&" + U)])
    c.guard(v)
    c.block("hit")
    # p and q have distinct SSA names but the caller may pass the same address/object.
    c.op("mem.store", a=[(q, "&" + U), ("%a1", U)])
    after = v if old else c.op("mem.load", U, a=[(p, "&" + U)])
    c.payload(after)
    c.finish_pair()
    return c


def raw_parts(c, box):
    tag = c.op("union.tag", "int", a=[(box, U)])
    bits = c.op("union.raw", "%slot", a=[(box, U)])
    return tag, bits


def raw_rebox(mixed=False, phi=False):
    c = Case("raw_" + ("mixed" if mixed else "same") + ("_phi" if phi else "_source"), [U, U, "&" + U, "%ptr", "bool"])
    c.g.runtime("pys_ubox")
    if phi:
        c.op("cbr", a=[("%a4", "bool")], b=["left", "right"])
        c.block("left")
        t0, p0 = raw_parts(c, "%a0")
        _, bad0 = raw_parts(c, "%a1") if mixed else (t0, p0)
        bad0 = c.op("cast", "int", "bits", [(bad0, "%slot")])  # (the bits as an int, which a phi joins as unionslots does)
        c.op("br", b=["merge"])
        c.block("right")
        t1, p1 = raw_parts(c, "%a1")
        _, bad1 = raw_parts(c, "%a0") if mixed else (t1, p1)
        bad1 = c.op("cast", "int", "bits", [(bad1, "%slot")])
        c.op("br", b=["merge"])
        c.block("merge")
        tag = c.op("phi", "int", a=[(t0, "int"), (t1, "int")], b=["left", "right"])
        bits = c.op("phi", "int", a=[(bad0, "int"), (bad1, "int")], b=["left", "right"])
    else:
        tag, bits = raw_parts(c, "%a0")
        if mixed:
            _, bits = raw_parts(c, "%a1")
    c.op("rt", "%ptr", "ubox", [(tag, "int"), (bits, "*T")])
    c.ret()
    return c


def raw_interpret(direct=False):
    c = Case("raw_direct_int_interpret" if direct else "raw_unguarded_unpack")
    _, bits = raw_parts(c, "%a0")
    if direct:
        c.op("num.cmp", "bool", "==", [(bits, "int"), ("9", "int")])
    else:
        c.op("slot.unpack", "float", a=[(bits, "%slot")])
    c.ret()
    return c


def int_slot(c, name):
    slot = Ins("slot", "int", name)
    c.fn.n += 1
    slot.r = [c.fn.n]
    c.fn.slots.append(slot)
    return "%" + name + "." + str(slot.r[0])


def split_read(c, tag, pay, test="float", branch="cbr", first="float"):
    # the read of a split local: its payload as a float where its tag is a float's, else as an int
    t = c.op("mem.load", "int", a=[(tag, "&int")])
    p = c.op("mem.load", "int", a=[(pay, "&int")])
    if test == "arithmetic":
        c.op("scalar.bin", "int", "add", [(t, "int"), ("1", "int")])
    hit = c.op("num.cmp", "bool", "==", [(t, "int"), ("100" if test == "no_member" else str(c.g.utags["float"]), "int")])
    if branch == "br":
        c.op("br", b=["isfloat"])
    else:
        c.op("cbr", a=[(hit, "bool")], b=["is" + first, "isint" if first == "float" else "isfloat"])
    for member in ("float", "int"):
        c.block("is" + member)
        word = c.op("slot.pack", "%slot", a=[(p, "int")])
        value = c.op("cast", "*" + member, "bits", [(word, "%slot")])
        c.op("slot.unpack", member, a=[(value, "*" + member)])
        c.ret()


def split_local(mode="good"):
    # An int | float local as unionslots splits it, a tag slot and a payload slot (y: int | float
    # = 0.5, then y = x where a test of the tag of x: int | float | str found an int), read after
    # the branches join. No ubox reads the tag's loads: only the test does. mode names what a
    # control breaks.
    c = Case("split_local_" + mode, [W, "int"])
    tag = int_slot(c, "y.tag")
    pay = int_slot(c, "y.pay")
    half = c.op("slot.pack", "%slot", a=[("0.5", "float")])
    bits = c.op("cast", "int", "bits", [(half, "%slot")])
    c.op("mem.store", a=[(tag, "&int"), (str(c.g.utags["float"]), "int")])
    if mode != "no_default":
        c.op("mem.store", a=[(pay, "&int"), (bits, "int")])
    c.guard("%a0", "int", yes="narrowed", no="join", typ=W)
    c.block("narrowed")
    payload = c.op("union.payload", "*int", "int", [("%a0", W)])
    c.op("mem.store", a=[(tag, "&int"), ("%a1" if mode == "any_int" else str(c.g.utags["float" if mode == "wrong_tag" else "int"]), "int")])
    c.op("mem.store", a=[(pay, "&int"), (payload, "int")])
    c.op("br", b=["join"])
    c.block("join")
    split_read(c, tag, pay, test=mode if mode in ("arithmetic", "no_member") else "float",
               branch="br" if mode == "no_test" else "cbr", first="int" if mode == "other_member" else "float")
    return c


def split_conditional(mode="good"):
    # The same local given by a conditional expression (y: int | float = x if c else 0.5, where x
    # is an int by a test of its tag): the tag and the payload stored are phis of each branch's.
    c = Case("split_conditional_" + mode, [W, "int", "bool"])
    tag = int_slot(c, "y.tag")
    pay = int_slot(c, "y.pay")
    c.guard("%a0", "int", yes="narrowed", no="miss", typ=W)
    c.block("miss")
    c.ret()
    c.block("narrowed")
    payload = c.op("union.payload", "*int", "int", [("%a0", W)])
    c.op("cbr", a=[("%a2", "bool")], b=["left", "right"])
    c.block("left")
    c.op("br", b=["join"])
    c.block("right")
    half = c.op("slot.pack", "%slot", a=[("0.5", "float")])
    bits = c.op("cast", "int", "bits", [(half, "%slot")])
    c.op("br", b=["join"])
    c.block("join")
    numbers = [str(c.g.utags["int"]), str(c.g.utags["float"])]
    if mode == "crossed":
        numbers.reverse()
    t = c.op("phi", "int", a=[(numbers[0], "int"), ("%a1" if mode == "any_int" else numbers[1], "int")], b=["left", "right"])
    p = c.op("phi", "int", a=[(payload, "int"), (bits, "int")], b=["left", "right"])
    c.op("mem.store", a=[(tag, "&int"), (t, "int")])
    c.op("mem.store", a=[(pay, "&int"), (p, "int")])
    split_read(c, tag, pay)
    return c


cases = [
    (False, basic("missing_guard", "none")),
    (True, basic("matching_guard", "good")),
    (True, basic("machine_tag_guard", "machine")),
    (False, basic("different_box", "other")),
    (False, basic("wrong_member", "wrong")),
    (False, basic("wrong_unpack_type", "unpack")),
    (False, narrowed_spoof()),
    (False, optional_spoof()),
    (False, pointer_spoof()),
    (False, unknown_producer()),
    (True, exclusion()),
    (False, joined()),
    (False, same_successor()),
    (False, loop_backedge()),
    (False, cold_failure_path()),
    (False, mutated("store_then_reload")),
    (True, mutated("store_preserves_old_box", old=True)),
    (True, mutated("unchanged_reload", untouched=True)),
    (False, mutated("call_then_reload", call=True)),
    (True, mutated("call_preserves_old_box", old=True, call=True)),
    (False, exceptional()),
    (True, exceptional(old=True)),
    (False, aliased_store()),
    (True, aliased_store(old=True)),
    (False, aliased_store("gep")),
    (True, aliased_store("gep", old=True)),
    (False, aliased_store("field")),
    (True, aliased_store("field", old=True)),
]
if "union.raw" in IROPS:
    cases += [(True, raw_rebox()), (False, raw_rebox(mixed=True)),
              (True, raw_rebox(phi=True)), (False, raw_rebox(mixed=True, phi=True)),
              (False, raw_interpret()), (False, raw_interpret(direct=True))]



class UnionProofTests(unittest.TestCase):
    def test_cast_and_optional_proofs_share_one_definition_scan(self):
        for cast in (False, True):
            with self.subTest(cast=cast):
                c = Case("definition_scans", ["opt[str]", "%ptr"])
                if cast:
                    c.op("cast", "str", "bits", [("%a1", "%ptr")])
                check = c.op("ptr.cmp", "bool", "!=", [("%a0", "opt[str]"), ("null", "None")])
                c.op("cbr", a=[(check, "bool")], b=["some", "none"])
                c.block("some")
                c.g.runtime("pys_text_len")
                c.op("rt", "int", "text.len", [("%a0", "str")])
                c.ret()
                c.block("none")
                c.ret()
                with patch.object(ircheck, "value_definitions", wraps=ircheck.value_definitions) as scans:
                    c.g.verify(c.fn, False)
                self.assertEqual(scans.call_count, 1)

    def test_invalidating_an_object_visits_only_its_own_field_keys(self):
        class NoScan(dict):
            def __iter__(self):
                raise AssertionError("scanned every tracked domain for one object")

        c = Case("field_invalidation", ["Node", "Node"])
        c.ret()
        proof = UnionProof(c.fn, c.g.utags)
        state = UnionState(proof.base, proof.full)
        for obj in ("%a0", "%a1"):
            for index in (1, 2):
                state.set(proof.field_key(state, obj, index, "Node"), ["str"])
        state.d = NoScan(state.d)
        proof.forget_fields(state, "%a0")
        self.assertNotIn("MF:a0#1", state.d)
        self.assertNotIn("MF:a0#2", state.d)
        self.assertEqual(state.d["MF:a1#1"], ["str"])
        self.assertEqual(state.d["MF:a1#2"], ["str"])

    def test_field_identity_survives_only_matching_storage_on_all_paths(self):
        c = Case("field_identity", ["Node"])
        obj = c.op("mem.load", "Node", a=[("%owner.1", "&Node")])
        c.ret()
        proof = UnionProof(c.fn, c.g.utags)
        left = UnionState(proof.base, proof.full)
        left.wloaded()[obj] = "%owner.1"
        left.set("U:" + obj, ["Node"])
        left.set("MU:%owner.1", ["Node"])
        right = left.clone()
        same = union_join(left, right)
        self.assertEqual(proof.field_key(same, obj, 1, "Node"), "MF:owner.1#1")
        # (a copy shares its source's tables until it writes one: writes go through the writers)
        del right.wloaded()[obj]
        changed = union_join(left, right)
        self.assertEqual(changed.eq["U:" + obj], changed.eq["MU:%owner.1"])
        self.assertNotEqual(proof.field_key(changed, obj, 1, "Node"), "MF:owner.1#1")
        self.assertFalse(left.same(right))

    def test_a_copy_and_its_source_write_their_own_tables(self):
        # (a copy shares its source's tables until either writes one, which it copies first:
        # neither sees the other's writes, through any table, #1644)
        def filled():
            s = UnionState({}, ["?", "None", "int", "str"])
            s.set("U:%t1", ["int"])
            s.copy("U:%t2", "U:%t1")
            s.wloaded()["%t3"] = "%x.1"
            s.boolean("%t4", s.conditional("U:%t1", True), s.conditional("U:%t1", False))
            s.test("%t5", "U:%t1", ["int"], ["str"])
            return s

        writes = {
            "d": lambda s: s.narrow("U:%t1", []),
            "eq": lambda s: s.forget("U:%t2"),
            "loaded": lambda s: s.wloaded().pop("%t3"),
            "bt": lambda s: s.wbt().pop("%t5"),
            "bf": lambda s: s.wbf().pop("%t5"),
            "truth": lambda s: s.cond("%t4", True),
        }
        for name, write in writes.items():
            for writer in ("copy", "source"):
                with self.subTest(table=name, writer=writer):
                    source = filled()
                    copy = source.clone()
                    untouched = filled()
                    write(copy if writer == "copy" else source)
                    self.assertTrue((source if writer == "copy" else copy).same(untouched))
                    self.assertFalse(source.same(copy))
        # (a state that adopts another's tables takes its claim to them: the other copies first)
        left = filled()
        merged = union_join(left.conditional("U:%t1", True), left.conditional("U:%t1", False))
        state = filled()
        state.adopt(merged)
        before = filled()
        before.adopt(union_join(before.conditional("U:%t1", True), before.conditional("U:%t1", False)))
        merged.narrow("U:%t1", [])
        self.assertTrue(state.same(before))

    def test_a_join_of_many_keys_or_booleans_compares_each_name_a_few_times(self):
        # (union_join keeps a join's first keys' representatives and its booleans in lists, which
        # a join of a few needs no table for, #1644; past SCAN, an index finds them, or a join of
        # n independent keys or booleans compared O(n^2) names: counted here through ==)
        compared = [0]

        class Name(str):
            def __eq__(self, other):
                compared[0] += 1
                return str.__eq__(self, other)

            __hash__ = str.__hash__

        n = 400
        keys = [f"U:%t{i}" for i in range(n)]

        def state(booleans):
            s = UnionState({}, ["?", "int", "str"])
            for k in keys:
                s.set(k, ["int", "str"])
            for i in range(booleans):
                s.cond(Name(f"%b{i}"), True)
            return s

        reps = {k: Name("v:" + k) for k in keys}
        for booleans in (0, n):
            with self.subTest(booleans=booleans), patch.dict(union_state.VALUE_REPS, reps):
                left, right = state(booleans), state(booleans)
                compared[0] = 0
                merged = union_join(left, right)
                self.assertEqual(len(merged.d), n)
                self.assertEqual(len({merged.eq[k] for k in keys}), n)
                self.assertEqual(merged.truth, {f"%b{i}": 2 for i in range(booleans)})
                # (a boolean's own table reads and writes compare it about 20 times, n or 2n
                # times as many without the index)
                self.assertLess(compared[0], 40 * n)

    def test_retain_rebases_each_group_on_its_least_kept_key(self):
        # (retain rebases equalities in place rather than rebuilding them in sorted order, #1644:
        # each kept key's representative is the least kept key that shared its old one)
        def rebuilt(eq, kept):
            representatives, equal = {}, {}
            for k in sorted(eq):
                if k in kept:
                    representatives.setdefault(eq[k], k)
                    equal[k] = representatives[eq[k]]
            return equal

        groups = [
            {"U:%t1": "U:%t1", "U:%t2": "U:%t1", "U:%t3": "U:%t1", "U:%t9": "U:%t9"},
            {"U:%t5": "U:%t2", "U:%t3": "U:%t2", "U:%t4": "U:%t4", "U:%t7": "U:%t4"},
            {"U:%t2": "U:%t1", "U:%t1": "U:%t3", "U:%t3": "U:%t3", "U:%t4": "U:%t2"},
            {"U:%t8": "U:%t8", "U:%t6": "U:%t8", "M:@g": "U:%t8"},
        ]
        for eq in groups:
            for dead in [[], ["%t1"], ["%t3"], ["%t1", "%t2"], ["%t8"], ["%t4", "%t5"]]:
                for owned in (False, True):
                    with self.subTest(eq=eq, dead=dead, owned=owned):
                        names = [k[k.find(":") + 1:] for k in eq]
                        values = {v: True for v in names if v not in dead}
                        s = UnionState({}, ["int", "str"])
                        s.eq = dict(eq) if owned else eq
                        before = dict(eq)
                        if owned:
                            s.mine = 63
                        s.retain(live_sets({"b": values})["b"])
                        kept = {k for k in eq if not k[k.find(":") + 1:].startswith("%") or k[k.find(":") + 1:] in values}
                        self.assertEqual(s.eq, rebuilt(eq, kept))
                        self.assertEqual(eq, before)

    def test_forgetting_a_key_reads_its_group_and_not_every_key(self):
        # (a state names the other keys that each key stands for, others: forget rebases the
        # group it reads there, and none for a key that stands alone. It searched every equality
        # for the group, so each value a long block set cost a look at all its values so far)
        class NoScan(dict):
            def __iter__(self):
                raise AssertionError("looked at every key for one key's group")

        s = UnionState({}, ["?", "int", "str"])
        for i in range(6):
            s.set(f"U:%t{i}", ["int"])
        for k in ("U:%t7", "U:%t8", "MU:@g.x"):
            s.copy(k, "U:%t3")
        self.assertEqual(s.others, {"U:%t3": ["U:%t7", "U:%t8", "MU:@g.x"]})
        s.eq = NoScan(s.eq)
        s.forget("U:%t1")  # a key alone
        s.set("U:%t2", ["str"])  # and one set again
        s.forget("U:%t9")  # no key of the state
        s.forget("U:%t3")  # a group's representative: the others stand on their least key
        self.assertEqual({k: s.eq[k] for k in ("U:%t7", "U:%t8", "MU:@g.x")}, {"U:%t7": "MU:@g.x", "U:%t8": "MU:@g.x", "MU:@g.x": "MU:@g.x"})
        self.assertEqual(s.others, {"MU:@g.x": ["U:%t7", "U:%t8"]})
        s.forget("U:%t7")  # a member of it
        self.assertEqual(s.others, {"MU:@g.x": ["U:%t8"]})
        s.forget("MU:@g.x")  # its representative again: the last key stands alone
        self.assertEqual((s.eq["U:%t8"], s.others), ("U:%t8", {}))
        self.assertEqual(sorted(s.eq.keys()), ["U:%t0", "U:%t2", "U:%t4", "U:%t5", "U:%t8"])

    def test_equalities_stay_as_a_search_of_every_key_left_them(self):
        # (the equalities of states that set, copy and forget keys, against the search of them
        # all that forget made before others named each group; and others against the
        # equalities after each step, a join's and retain's too, in a state and its copies)
        def searched_forget(eq, k):
            rep = eq.get(k, k)
            eq.pop(k, None)
            group = sorted(x for x in eq if eq[x] == rep)
            for x in group:
                eq[x] = group[0]

        def named(eq):
            groups = {}
            for k in eq:
                if eq[k] != k:
                    groups.setdefault(eq[k], []).append(k)
            return {rep: sorted(groups[rep]) for rep in groups}

        keys = [f"U:%t{i}" for i in range(10)] + ["MU:%x.1", "MU:@g.y", "T:1", "B:%t3"]
        rng = random.Random(20261226)
        steps = 0
        for _ in range(60):
            states = [(UnionState({}, ["?", "int", "str"]), {})]
            for _ in range(80):
                at = rng.randrange(len(states))
                s, eq = states[at]
                op = rng.choice(["set", "set", "copy", "copy", "copy", "forget", "forget", "clone", "join", "retain", "narrow"])
                k, v = rng.choice(keys), rng.choice(keys)
                if op == "set":
                    s.set(k, ["int", "str"])
                    searched_forget(eq, k)
                    eq[k] = k
                elif op == "copy" and k != v:
                    s.copy(k, v)
                    searched_forget(eq, k)
                    eq.setdefault(v, v)
                    eq[k] = eq[v]
                elif op == "forget":
                    s.forget(k)
                    searched_forget(eq, k)
                elif op == "narrow":
                    s.narrow(k, ["int"])
                elif op == "clone" and len(states) < 4:
                    states.append((s.clone(), dict(eq)))
                elif op == "join" and len(states) > 1:
                    other = states[(at + 1) % len(states)][0]
                    joined = union_join(s, other)
                    states[at] = (joined, dict(joined.eq))
                elif op == "retain":
                    live = [f"%t{i}" for i in range(10) if rng.random() < 0.7] + ["%x.1"]
                    s.retain(live_sets({"b": {name: True for name in live}})["b"])
                    eq.clear()
                    eq.update(s.eq)
                steps += 1
                for state, expected in states:
                    self.assertEqual(state.eq, expected)
                    self.assertEqual({rep: sorted(state.others[rep]) for rep in state.others}, named(state.eq))
                    for rep in state.others:
                        self.assertEqual(state.eq[rep], rep)
        self.assertGreater(steps, 4000)

    def memory_states(self, proof, indexed):
        # states of one proof that hold keys of memory, each reached another way: set and
        # copied, joined, adopted, narrowed through a boolean's facts, and kept over an edge
        def new():
            return UnionState(proof.base, proof.full, None, proof.private if indexed else None)

        def filled(extra=""):
            s = new()
            s.set("U:%t1", ["int"])
            s.set("MU:@g.a", ["int", "str"])
            s.copy("U:%t2", "MU:@g.a")
            s.copy("MB:@g.b" + extra, "U:%t1")
            s.set("MT:%t5", ["int"])
            s.set("MU:%x.1", ["str"])
            s.set(proof.field_key(s, "%a0", 1, "Node"), ["str"])
            s.set(proof.field_key(s, "%a1", 2, "Node"), ["int"])
            s.wloaded()["%t9"] = "@g.a"
            return s

        states = {"filled": filled()}
        states["joined"] = union_join(filled(), filled("2"))
        states["shared"] = union_join(filled(), filled())
        adopted = new()
        adopted.set("U:%t7", ["int"])
        adopted.adopt(union_join(filled(), filled("3")))
        states["adopted"] = adopted
        # (a boolean whose facts name a key that the state's domains lack: assume gains it)
        told = new()
        told.set("U:%t1", ["int"])
        told.put_bool("%t4", 3, {"MU:@g.c": ["int"], "MT:%t6": ["str"]}, {"MU:@g.c": ["str"]})
        states["implied"] = union_join(told.clone(), told.clone())
        told.cond("%t4", True)
        states["assumed"] = told
        kept = filled()
        kept.set("MU:%t8", ["int"])
        kept.retain(live_sets({"b": {"%t1": True, "%t2": True, "%t5": True, "%x.1": True, "%a0": True}})["b"])
        states["kept"] = kept
        narrowed = filled()
        narrowed.narrow("MT:@g.d", ["int"])
        states["narrowed"] = narrowed
        return states

    def memory_proof(self):
        c = Case("memory_keys", ["Node", "Node"])
        c.ret()
        proof = UnionProof(c.fn, c.g.utags)
        proof.private = {"%x.1": True}
        proof.roots = {"@g.a": "@g.a", "@g.b": "@g.b", "%t5": "%t5"}
        return proof

    def test_a_write_of_memory_forgets_what_a_look_at_every_key_would(self):
        # (killmem forgets the keys the state names, UnionState.mem, where it looked at each
        # key of the state: both leave the same facts, whatever made the state)
        proof = self.memory_proof()
        writes = [("", -1), ("", FXBIT["wG"]), ("", FXBIT["wO"]), ("", RAWW), ("@g.a", -1), ("%t5", -1), ("%t99", -1)]
        compared = 0
        for address, effects in writes:
            indexed, searched = self.memory_states(proof, True), self.memory_states(proof, False)
            for name in indexed:
                with self.subTest(address=address, effects=effects, state=name):
                    s, t = indexed[name], searched[name]
                    self.assertIsNotNone(s.private)
                    self.assertIsNone(t.private)
                    before = len(s.d)
                    proof.killmem(s, address, effects)
                    proof.killmem(t, address, effects)
                    self.assertTrue(s.same(t), (s.d, t.d))
                    self.assertEqual(s.d, t.d)
                    compared += before - len(s.d)
                    # (and again, as the next call that may write)
                    proof.killmem(s)
                    proof.killmem(t)
                    self.assertTrue(s.same(t))
                    self.assertFalse([k for k in s.d if k.startswith("MF:") or k.startswith("MU:@g") or k.startswith("MT:%t")])
                    self.assertEqual(s.d["MU:%x.1"] if "MU:%x.1" in s.d else ["str"], ["str"])
        self.assertGreater(compared, 40)
        # (a copy and its source each name their own keys: what one forgets, the other still has
        # and still forgets, and so a join that shares a state's table)
        source = self.memory_states(proof, True)["filled"]
        copy = source.clone()
        proof.killmem(copy)
        self.assertEqual((("MU:@g.a" in source.d), ("MU:@g.a" in copy.d)), (True, False))
        joined = union_join(source, source.clone())
        proof.killmem(joined)
        self.assertIn("MU:@g.a", source.d)
        proof.killmem(source)
        self.assertNotIn("MU:@g.a", source.d)
        self.assertFalse([k for k in source.d if k.startswith("MF:")])
        # (the control: a state that did not learn of the keys it gained keeps them, which the
        # comparison above tells)
        with patch.object(UnionState, "put", lambda self, k, domain: self.wd().__setitem__(k, domain)):
            s = UnionState(proof.base, proof.full, None, proof.private)
            s.set("MU:@g.a", ["int"])
            proof.killmem(s)
            self.assertIn("MU:@g.a", s.d)

    def test_a_write_of_memory_looks_only_at_the_keys_of_memory(self):
        # (a block of many statements has a key for each value it has made: a call that may
        # write looked at them all, so the proof's time grew with the square of the block's
        # length. It reads the keys of memory the state names)
        class NoScan(dict):
            def __iter__(self):
                raise AssertionError("looked at every key for a write of memory")

        c = Case("memory_scan", ["Node"])
        c.op("mem.load", U, a=[("@g.a", "&" + U)])
        c.ret()
        proof = UnionProof(c.fn, c.g.utags)
        proof.private = {"%x.1": True}
        s = UnionState(proof.base, proof.full)
        self.assertIsNone(s.private)
        proof.transfer(s, c.b.code[0], "entry", False)  # (a proof's first transfer makes the state name them)
        self.assertIsNotNone(s.private)
        for i in range(50):
            s.set(f"U:%t{100 + i}", ["int"])
        s.set("MU:@g.a", ["int", "str"])
        s.set("MU:%x.1", ["str"])
        self.assertEqual(s.mem, {"MU:@g.a": True})
        s.d = NoScan(s.d)
        proof.killmem(s)
        self.assertNotIn("MU:@g.a", s.d.keys())
        self.assertIn("MU:%x.1", s.d.keys())
        self.assertEqual(s.mem, {})
        proof.killmem(s)
        self.assertEqual([k for k in (f"U:%t{100 + i}" for i in range(50)) if k not in s.d.keys()], [])
        # (a state that names none is read key by key, as before)
        t = UnionState(proof.base, proof.full)
        t.set("MU:@g.a", ["int"])
        t.d = NoScan(t.d)
        with self.assertRaises(AssertionError):
            proof.killmem(t)

    def test_an_edge_keeps_no_string_constants_tag(self):
        # (what a string or bytes constant's symbol is, "U:@s.", is said again at each use,
        # UnionProof.box: an edge drops it, with what conditions say of it, and keeps the keys
        # that were equal to it equal to each other, and every other key of no register)
        s = UnionState({}, ["None", "int", "str"])
        s.set("U:@s.3", ["int", "str"])
        s.copy("MU:%x.1", "U:@s.3")
        s.copy("U:%t5", "U:@s.3")
        for k, domain in (("U:@f.g", ["int", "str"]), ("U:@pys_dyn_none_box", ["None"]), ("U:null", ["None"]), ("MU:@g.a", ["str"]),
                          ("MF:t3#2", ["str"]), ("T:3", ["str"]), ("B:7", ["int"]), ("B:@s.3", ["str"])):
            s.set(k, domain)
        s.put_bool("%t4", 3, {"U:@s.3": ["str"], "MU:%x.1": ["str"]}, {"U:@s.3": ["int"]})
        self.assertEqual(s.eq["MU:%x.1"], "U:@s.3")
        s.retain(live_sets({"b": {"%x.1": True, "%t5": True, "%t4": True}})["b"])
        self.assertEqual(sorted(s.d), ["B:7", "B:@s.3", "MF:t3#2", "MU:%x.1", "MU:@g.a", "T:3", "U:%t5", "U:@f.g", "U:@pys_dyn_none_box", "U:null"])
        self.assertEqual(s.dom("MU:%x.1"), ["int", "str"])
        self.assertEqual({k: s.eq[k] for k in s.eq if s.eq[k] != k}, {"U:%t5": "MU:%x.1"})
        self.assertEqual(s.others, {"MU:%x.1": ["U:%t5"]})
        self.assertNotIn("U:@s.3", s.eq)
        self.assertEqual((s.b1, s.y1, s.n1), ("%t4", {"MU:%x.1": ["str"]}, {}))
        # (a narrowing of one still narrows the other)
        s.narrow("U:%t5", ["str"])
        self.assertEqual(s.dom("MU:%x.1"), ["str"])
        # (a block that reads none of them keeps the keys of no register: not the string's)
        s.set("U:@s.3", ["int", "str"])
        s.retain(live_sets({"b": {}})["b"])
        self.assertEqual(sorted(s.d), ["B:7", "B:@s.3", "MF:t3#2", "MU:@g.a", "T:3", "U:@f.g", "U:@pys_dyn_none_box", "U:null"])

    def test_union_store_into_recursive_alias_admits_all_source_members(self):
        g = Gen()
        g.recursive["Tree"] = "opt[union[int,float,list[rec[Tree]]]]"
        self.assertEqual(ircheck.type_view(g, U, "rec[Tree]", False, ""), "alias")
        self.assertEqual(ircheck.type_view(g, "opt[" + U + "]", "rec[Tree]", False, ""), "alias")
        self.assertEqual(ircheck.type_view(g, W, "rec[Tree]", False, ""), "")
        g.recursive["Tree"] = "union[int,float,list[rec[Tree]]]"
        self.assertEqual(ircheck.type_view(g, "opt[" + U + "]", "rec[Tree]", False, ""), "optional")

    def test_repeated_declarations_parse_each_type_once_per_proof(self):
        c = Case("repeated_global_domains")
        c.op("mem.load", U, a=[("@g.g0", "&" + U)])
        c.op("mem.load", "opt[" + U + "]", a=[("@g.optional", "&opt[" + U + "]")])
        c.guard()
        c.block("hit")
        c.payload()
        c.finish_pair()
        globals = {"g" + str(n): U for n in range(256)}
        globals["optional"] = "opt[" + U + "]"
        globals["unreferenced"] = "NeverRead"
        with patch.object(union_proof, "umembers", wraps=union_proof.umembers) as parsed:
            proof = UnionProof(c.fn, c.g.utags, globals=globals)
            proof.run()
            self.assertEqual(proof.bad, [])
            self.assertLessEqual(parsed.call_count, 2)
        self.assertIn("NeverRead", proof.full)
        self.assertEqual(proof.base["MU:@g.optional"], ["None", "float", "int"])
        # A new proof must use changed declarations, including newly added members.
        globals["g0"] = W
        fresh = UnionProof(c.fn, c.g.utags, globals=globals)
        self.assertEqual(fresh.base["MU:@g.g0"], ["float", "int", "str"])
        self.assertEqual(proof.base["MU:@g.g0"], ["float", "int"])

    def test_shared_type_domains_survive_narrowing_and_optional_boxing(self):
        c = Case("shared_global_domains", ["int"])
        c.g.runtime("pys_ubox_opt")
        c.op("mem.load", U, a=[("@g.first", "&" + U)])
        c.op("mem.load", U, a=[("@g.second", "&" + U)])
        result = c.op("rt", "%ptr", "ubox_opt", [("%a0", "int")])
        box = c.b.code[-1]
        c.ret()
        proof = UnionProof(c.fn, c.g.utags, globals={"first": U, "second": U})
        first, second = "MU:@g.first", "MU:@g.second"
        state = UnionState(proof.base, proof.full)
        other = state.clone()
        state.narrow(first, ["int"])
        self.assertEqual(state.dom(first), ["int"])
        self.assertEqual(state.dom(second), ["float", "int"])
        self.assertEqual(other.dom(first), ["float", "int"])
        state.set("T:%a0", proof.base[second])
        proof.transfer(state, box, "entry", False)
        self.assertEqual(state.dom("U:" + result), ["None", "float", "int"])
        self.assertEqual(state.dom("T:%a0"), ["float", "int"])
        self.assertEqual(proof.base[first], ["float", "int"])
        self.assertEqual(proof.base[second], ["float", "int"])
        # An untracked machine type never replaces an earlier native domain,
        # including when its empty result has already been cached.
        proof.typebase(first, "%ptr")
        proof.typebase(first, "%ptr")
        self.assertEqual(proof.base[first], ["float", "int"])

    def test_global_storage_seeding_uses_all_operands_without_losing_types(self):
        for tag in ("int", "float"):
            with self.subTest(tag=tag):
                c = Case("referenced_global_storage", ["%ptr"])
                c.g.runtime("pys_ubox")
                c.op("br", b=["late"])
                c.block("unreachable")
                c.op("mach.load", "int", a=[("@d.unreachable", "%ptr")])
                c.ret()
                c.block("late")
                c.op("phi", "%ptr", a=[("@d.phi", "%ptr")], b=["entry"])
                c.op("icall", "None", a=[("%a0", "%ptr")])
                for address in ("@g.named", "@d.hidden"):
                    value = c.op("mach.load", "int", a=[(address, "%ptr")])
                    c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (value, "*T")])
                c.ret()
                globals = {"named": "float", "named_extra": "str", "unused": "NeverRead"}
                declarations = [Val("@d.unused" + str(n), U) for n in range(256)]
                # Hidden declarations retain their original override order.
                declarations.extend([Val("@g.named", "int"), Val("@d.hidden", "int"),
                                     Val("@d.unreachable", "bool"), Val("@d.phi", "int")])
                proof = UnionProof(c.fn, c.g.utags, globals=globals, declarations=declarations)
                self.assertEqual(proof.memtypes, {"@g.named": "int", "@d.hidden": "int",
                                                 "@d.unreachable": "bool", "@d.phi": "int"})
                self.assertIn("NeverRead", proof.full)
                proof.run()
                if tag == "int":
                    self.assertEqual(proof.bad, [])
                else:
                    self.assertTrue(proof.bad)
                    self.assertTrue(all("ubox needs matching tag and payload provenance" in error
                                        for error in proof.bad))

    def test_switch_cases_and_default_refine_union_members(self):
        for typ, members in ((U, ("int", "float")), (W, ("int", "float", "str"))):
            for wrong in (False, True):
                with self.subTest(typ=typ, wrong=wrong):
                    c = Case("switch_members", [typ])
                    tag = c.op("union.tag", "int", a=[("%a0", typ)])
                    c.op("switch", a=[(tag, "int")] + [(str(c.g.utags[t]), "int") for t in members[:-1]],
                         b=[members[-1]] + list(members[:-1]))
                    for t in members:
                        c.block(t)
                        c.payload(member="float" if wrong and t == "int" else t, typ=typ)
                        c.ret()
                    self.assertFalse(simple_union_proof(c.fn, c.g.utags))
                    with redirect_stderr(StringIO()):
                        if wrong:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)
                        else:
                            c.g.verify(c.fn, False)

    def test_switch_shared_destinations_join_their_domains(self):
        for shared_default in (False, True):
            with self.subTest(shared_default=shared_default):
                c = Case("switch_shared", [W])
                tag = c.op("union.tag", "int", a=[("%a0", W)])
                labels = ["hit", "hit", "miss"] if shared_default else ["miss", "hit", "hit"]
                c.op("switch", a=[(tag, "int"), (str(c.g.utags["int"]), "int"), (str(c.g.utags["float"]), "int")], b=labels)
                c.block("hit")
                c.payload(typ=W)
                c.finish_pair()
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    c.g.verify(c.fn, False)

    def test_switch_unknown_or_noncanonical_literals_do_not_prune_case_edges(self):
        for literal in ("01", "-0", "999", "-1", str(2**64 + 1)):
            with self.subTest(literal=literal):
                c = Case("switch_literal", [U])
                if literal == "-0":
                    c.g.utags["int"] = 0
                tag = c.op("union.tag", "int", a=[("%a0", U)])
                c.op("switch", a=[(tag, "int"), (literal, "int")], b=["miss", "hit"])
                c.block("hit")
                c.payload(member="float")
                c.finish_pair()
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    c.g.verify(c.fn, False)

    def test_switch_unknown_literal_does_not_exclude_the_unknown_tag_domain(self):
        c = Case("switch_unknown_default", [W])
        tag = c.op("union.tag", "int", a=[("%a0", W)])
        c.op("switch", a=[(tag, "int")] + [(str(c.g.utags[t]), "int") for t in ("int", "float", "str")] + [("999", "int")],
             b=["default", "exit", "exit", "exit", "exit"])
        c.block("default")
        c.payload(typ=W)
        c.ret()
        c.block("exit")
        c.ret()
        proof = UnionProof(c.fn, c.g.utags)
        # '?' denotes many numeric IDs, so excluding 999 cannot exhaust it.
        proof.base["U:%a0"] = ["?", "float", "int", "str"]
        proof.run()
        self.assertIn("default", proof.badblocks)
        self.assertTrue(any("union.payload needs tag int" in error for error in proof.bad))

    def test_switch_unrelated_selectors_do_not_prove_a_union_payload(self):
        for source in ("integer", "other_union", "mixed_select"):
            with self.subTest(source=source):
                c = Case("switch_unrelated", [U, U, "int", "bool"])
                tag = "%a2" if source == "integer" else c.op("union.tag", "int", a=[("%a1", U)])
                if source == "mixed_select":
                    own = c.op("union.tag", "int", a=[("%a0", U)])
                    tag = c.op("select", "int", a=[("%a3", "bool"), (own, "int"), (tag, "int")])
                c.op("switch", a=[(tag, "int"), (str(c.g.utags["int"]), "int")], b=["miss", "hit"])
                c.block("hit")
                c.payload()
                c.finish_pair()
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    c.g.verify(c.fn, False)

    def test_switch_preserves_tag_transport_and_destination_phis(self):
        for transport in ("select", "phi", "slot", "machine", "destination_phi"):
            with self.subTest(transport=transport):
                c = Case("switch_transport", [U, "bool"])
                tag = c.op("mach.load" if transport == "machine" else "union.tag", "int", a=[("%a0", "%ptr" if transport == "machine" else U)])
                predecessor = "entry"
                if transport == "select":
                    tag = c.op("select", "int", a=[("%a1", "bool"), (tag, "int"), (tag, "int")])
                elif transport == "phi":
                    c.op("cbr", a=[("%a1", "bool")], b=["left", "right"])
                    for label in ("left", "right"):
                        c.block(label)
                        c.op("br", b=["merge"])
                    c.block("merge")
                    tag = c.op("phi", "int", a=[(tag, "int"), (tag, "int")], b=["left", "right"])
                    predecessor = "merge"
                elif transport == "slot":
                    slot = Ins("slot", "int", "tag")
                    c.fn.n += 1
                    slot.r = [c.fn.n]
                    c.fn.slots.append(slot)
                    address = "%tag." + str(slot.r[0])
                    c.op("mem.store", a=[(address, "&int"), (tag, "int")])
                    tag = c.op("mem.load", "int", a=[(address, "&int")])
                c.op("switch", a=[(tag, "int"), (str(c.g.utags["int"]), "int")], b=["miss", "hit"])
                c.block("hit")
                value = c.op("phi", U, a=[("%a0", U)], b=[predecessor]) if transport == "destination_phi" else "%a0"
                c.payload(value)
                c.finish_pair()
                c.g.verify(c.fn, False)

    def test_switch_old_tag_does_not_prove_reloaded_mutable_storage(self):
        for old in (False, True):
            with self.subTest(old=old):
                c = Case("switch_mutated")
                value = c.op("mem.load", U, a=[("%a2", "&" + U)])
                tag = c.op("union.tag", "int", a=[(value, U)])
                c.op("mem.store", a=[("%a2", "&" + U), ("%a1", U)])
                c.op("switch", a=[(tag, "int"), (str(c.g.utags["int"]), "int")], b=["miss", "hit"])
                c.block("hit")
                after = value if old else c.op("mem.load", U, a=[("%a2", "&" + U)])
                c.payload(after)
                c.finish_pair()
                with redirect_stderr(StringIO()):
                    if old:
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_switch_does_not_supply_a_missing_nonnull_precondition(self):
        for guarded in (False, True):
            with self.subTest(guarded=guarded):
                typ = "opt[" + U + "]"
                c = Case("switch_nullable", [typ])
                if guarded:
                    condition = c.op("ptr.cmp", "bool", "!=", [("%a0", typ), ("null", "None")])
                    c.op("cbr", a=[(condition, "bool")], b=["read", "miss"])
                    c.block("read")
                tag = c.op("union.tag", "int", a=[("%a0", U)])
                c.op("switch", a=[(tag, "int"), (str(c.g.utags["int"]), "int")], b=["miss", "hit"])
                c.block("hit")
                c.payload()
                c.finish_pair()
                errors = StringIO()
                with redirect_stderr(errors):
                    if guarded:
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)
                        self.assertIn("union.tag needs a nonnull proof", errors.getvalue())

    def test_switch_refines_raw_provenance_without_permitting_reinterpretation(self):
        for mode in ("matching", "wrong", "other", "address"):
            with self.subTest(mode=mode):
                c = Case("switch_raw")
                tag, bits = raw_parts(c, "%a0")
                if mode == "other":
                    _, bits = raw_parts(c, "%a1")
                c.op("switch", a=[(tag, "int"), (str(c.g.utags["int"]), "int")], b=["miss", "hit"])
                c.block("hit")
                if mode == "address":
                    c.op("union.payload", "%slot", "int", [("%a0", U)])
                    address = "%t" + str(c.b.code[-1].r[0])
                    c.op("mach.load", "float", a=[(address, "%ptr")])
                else:
                    c.op("slot.unpack", "float" if mode == "wrong" else "int", a=[(bits, "%slot")])
                c.finish_pair()
                with redirect_stderr(StringIO()):
                    if mode == "matching":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_payload_source_alias_may_be_defined_later_in_block_order(self):
        c = Case("later_payload_source_alias", [U])
        slot = Ins("slot", U, "local")
        c.fn.n += 1
        slot.r = [c.fn.n]
        c.fn.slots.append(slot)
        address = "%local." + str(slot.r[0])
        c.op("mem.store", a=[(address, "&" + U), ("%a0", U)])
        c.guard(yes="loader")
        c.block("payload")
        c.payload("%future")
        payload = c.b.code[0]
        c.ret()
        c.block("miss")
        c.ret()
        c.block("loader")
        payload.a[0].v = c.op("mem.load", U, a=[(address, "&" + U)])
        c.op("br", b=["payload"])
        self.assertTrue(simple_union_proof(c.fn, c.g.utags))
        c.g.verify(c.fn, False)

    def test_cached_payload_origin_does_not_alias_raw_bits_or_other_parameters(self):
        for mode in ("valid", "other_parameter", "raw_bits", "collision"):
            with self.subTest(mode=mode):
                c = Case("payload_origin_" + mode, [U, U])
                values = []
                for p in range(2):
                    slot = Ins("slot", U, "local")
                    c.fn.n += 1
                    slot.r = [c.fn.n]
                    c.fn.slots.append(slot)
                    address = "%local." + str(slot.r[0])
                    c.op("mem.store", a=[(address, "&" + U), ("%a" + str(p), U)])
                    values.append(c.op("mem.load", U, a=[(address, "&" + U)]))
                c.guard(values[0])
                c.block("hit")
                c.payload(values[1] if mode == "other_parameter" else values[0])
                payload = c.b.code[0]
                if mode == "raw_bits":
                    c.op("union.tag", "int", a=[("%t" + str(payload.r[1]), U)])
                elif mode == "collision":
                    c.op("mem.load", U, a=[("%local.1", "&" + U)])
                    c.b.code[-1].r = [payload.r[1]]
                c.finish_pair()
                self.assertEqual(simple_union_proof(c.fn, c.g.utags), mode == "valid")
                if mode != "collision":
                    with redirect_stderr(StringIO()):
                        if mode == "valid":
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)

    def test_payload_definitions_may_follow_consumers_in_block_order(self):
        for mode in ("int", "float", "address"):
            with self.subTest(mode=mode):
                c = Case("later_payload_definition", [U])
                c.guard(yes="producer", no="miss")
                c.block("consumer")
                if mode == "address":
                    c.op("mach.load", "float", a=[("%future", "%ptr")])
                else:
                    c.op("slot.unpack", mode, a=[("%future", "%slot")])
                consumer = c.b.code[-1]
                c.ret()
                c.block("miss")
                c.ret()
                c.block("producer")
                bits = c.op("union.payload", "%slot", "int", [("%a0", U)])
                address = "%t" + str(c.b.code[-1].r[0])
                consumer.a[0].v = address if mode == "address" else bits
                c.op("br", b=["consumer"])
                self.assertEqual(simple_union_proof(c.fn, c.g.utags), mode == "int")
                with redirect_stderr(StringIO()):
                    if mode == "int":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_later_slot_changes_defer_to_full_control_flow_proof(self):
        for mode in ("store", "escape"):
            with self.subTest(mode=mode):
                c = Case("later_slot_change", [U, U, "%ptr"])
                slot = Ins("slot", U, "local")
                c.fn.n += 1
                slot.r = [c.fn.n]
                c.fn.slots.append(slot)
                address = "%local." + str(slot.r[0])
                c.op("mem.store", a=[(address, "&" + U), ("%a0", U)])
                value = c.op("mem.load", U, a=[(address, "&" + U)])
                c.guard(value)
                c.block("hit")
                value = c.op("mem.load", U, a=[(address, "&" + U)])
                c.payload(value)
                c.ret()
                c.block("miss")
                if mode == "store":
                    c.op("mem.store", a=[(address, "&" + U), ("%a1", U)])
                else:
                    c.op("icall", "None", a=[("%a2", "%ptr"), (address, "&" + U)])
                c.ret()
                self.assertFalse(simple_union_proof(c.fn, c.g.utags))
                c.g.verify(c.fn, False)

    def test_flag_sharing_a_local_number_keeps_the_union_storage_type(self):
        # A possibly unassigned local's "is assigned" flag shares its number (emission.py).
        # Named by number alone, the flag's bool replaced the declared union domain that a
        # path leaving the local unassigned contributes, so exclusion no longer proved str.
        t = "union[int,str]"
        for guarded in (True, False):
            with self.subTest(guarded=guarded):
                c = Case("flagged_union_slot", [t, "bool"])
                slot = Ins("slot", t, "local")
                c.fn.n += 1
                slot.r = [c.fn.n]
                flag = Ins("slot", "bool", "local")
                flag.k = 1
                flag.r = [c.fn.n]
                c.fn.slots += [slot, flag]
                address = slot_register(slot)
                self.assertEqual(slot_register(flag), "%local.def." + str(c.fn.n))
                c.op("cbr", a=[("%a1", "bool")], b=["assign", "join"])
                c.block("assign")
                c.op("mem.store", a=[(address, "&" + t), ("%a0", t)])
                c.op("mem.store", a=[(slot_register(flag), "&bool"), ("true", "bool")])
                c.op("br", b=["join"])
                c.block("join")
                if guarded:
                    c.guard(c.op("mem.load", t, a=[(address, "&" + t)]), typ=t, yes="hit", no="miss")
                    c.block("hit")
                    c.ret()
                    c.block("miss")
                c.payload(c.op("mem.load", t, a=[(address, "&" + t)]), member="str", typ=t)
                c.ret()
                self.assertFalse(simple_union_proof(c.fn, c.g.utags))
                with redirect_stderr(StringIO()):
                    if guarded:
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_repeated_union_shapes_are_validated_once_but_each_read_is_checked(self):
        for invalid in (False, True):
            with self.subTest(invalid=invalid):
                c = Case("repeated_union_shape", [U])
                for _ in range(20):
                    c.op("union.tag", "int", a=[("%a0", U)])
                if invalid:
                    c.b.code[-1].s = "int"
                c.ret()
                with patch.object(ircheck, "umembers", wraps=ircheck.umembers) as members:
                    with redirect_stderr(StringIO()):
                        if invalid:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)
                        else:
                            c.g.verify(c.fn, False)
                    self.assertEqual(members.call_count, 1)

    def test_fast_proof_keeps_multiple_tag_tests_tied_to_their_source(self):
        for interleaved in (False, True):
            for guarded in (0, 1):
                for extracted in (0, 1):
                    with self.subTest(interleaved=interleaved, guarded=guarded, extracted=extracted):
                        c = Case("multiple_tag_sources", [U, U])
                        tags = []
                        conditions = []
                        for n in range(2):
                            tags.append(c.op("union.tag", "int", a=[("%a" + str(n), U)]))
                            if interleaved:
                                conditions.append(c.op("num.cmp", "bool", "==", [(tags[n], "int"), (str(c.g.utags["int"]), "int")]))
                        if not interleaved:
                            for tag in tags:
                                conditions.append(c.op("num.cmp", "bool", "==", [(tag, "int"), (str(c.g.utags["int"]), "int")]))
                        c.op("cbr", a=[(conditions[guarded], "bool")], b=["hit", "miss"])
                        c.block("hit")
                        c.payload("%a" + str(extracted))
                        c.finish_pair()
                        if guarded != extracted:
                            self.assertFalse(simple_union_proof(c.fn, c.g.utags))
                        with redirect_stderr(StringIO()):
                            if guarded == extracted:
                                c.g.verify(c.fn, False)
                            else:
                                with self.assertRaises(SystemExit):
                                    c.g.verify(c.fn, False)

    def test_cached_graph_preserves_duplicate_edges_and_bypass_paths(self):
        for make_case in (same_successor, joined, cold_failure_path, loop_backedge):
            with self.subTest(case=make_case.__name__):
                c = make_case()
                calls = []

                def observe(fn, tags, at, successors, types, classes, calls=calls):
                    self.assertIsNotNone(at)
                    self.assertIsNotNone(successors)
                    self.assertIsNotNone(types)
                    cached = simple_union_proof(fn, tags, at, successors, types, classes)
                    self.assertEqual(cached, simple_union_proof(fn, tags, classes=classes))
                    self.assertFalse(cached)
                    calls.append(True)
                    return cached

                with patch("src.pystachy_compiler.ircheck.simple_union_proof", side_effect=observe):
                    with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                        c.g.verify(c.fn, False)
                self.assertEqual(calls, [True])

    def test_successors_leave_shared_edges_unchanged(self):
        # (gen_verify collects every block's successors in one list, and makes each block's own
        # list only for the checks that read them so, #1644: it changes no op's labels, which
        # ops may share)
        c = Case("borrowed_edges", [U])
        c.op("union.tag", "int", a=[("%a0", U)])
        c.op("cbr", a=[("true", "bool")], b=["next", "next"])
        shared = c.b.code[-1].b
        c.block("next")
        c.op("phi", "int", a=[("0", "int")], b=["entry"])
        c.op("cbr", a=[("true", "bool")], b=["next", "next"])
        c.b.code[-1].b = shared
        c.block("unused")
        c.ret()
        c.b.code[-1].b = NOLABELS
        before = [(i, i.b, list(i.b)) for b in c.fn.blocks for i in b.code]

        def observe(fn, tags, at, successors, types, classes):
            self.assertEqual(successors, [["next", "next"], ["next", "next"], []])
            return simple_union_proof(fn, tags, at, successors, types, classes)

        with patch.object(ircheck, "simple_union_proof", side_effect=observe) as proof:
            c.g.verify(c.fn, False)
        self.assertEqual(proof.call_count, 1)
        for instruction, labels, values in before:
            self.assertIs(instruction.b, labels)
            self.assertEqual(instruction.b, values)
        self.assertEqual(NOLABELS, [])

    def test_cached_graph_copies_before_adding_a_check_failure_edge(self):
        c = Case("accumulated_edges", [U])
        c.op("union.tag", "int", a=[("%a0", U)])
        c.op("check", s="message", a=[("true", "bool")], b=["right"])
        c.b.code[-1].x = "cold-key"
        c.fn.cold["cold-key"] = "left"
        for label in ["left", "right"]:
            c.block(label)
            c.ret()
        before = [(i, i.b, list(i.b)) for b in c.fn.blocks for i in b.code]

        def observe(fn, tags, at, successors, types, classes, before=before):
            self.assertEqual(successors[0], ["right", "left"])
            for _, labels, _ in before:
                self.assertIsNot(successors[0], labels)
            self.assertIsNot(successors[0], NOLABELS)
            return simple_union_proof(fn, tags, at, successors, types, classes)

        with patch.object(ircheck, "simple_union_proof", side_effect=observe) as proof:
            c.g.verify(c.fn, False)
        self.assertEqual(proof.call_count, 1)
        for instruction, labels, values in before:
            self.assertIs(instruction.b, labels)
            self.assertEqual(instruction.b, values)
        self.assertEqual(NOLABELS, [])

    def test_labels_outside_the_operation_table_are_rejected_unchanged(self):
        # The table gives a check one label and an ovf none: lowering reads a check's first
        # label and no other. The verifier once added such labels to a block's successors.
        for extra, check_labels, expected in [(False, [], "check with 0 labels"),
                                              (False, ["left", "left"], "check with 2 labels"),
                                              (True, ["left"], "ovf with 2 labels")]:
            with self.subTest(extra=extra, check_labels=check_labels):
                c = Case("accumulated_edges", [U])
                c.op("union.tag", "int", a=[("%a0", U)])
                if extra:
                    c.op("ovf", "int", "+", [("0", "int"), ("1", "int")], ["right", "left"])
                c.op("check", s="message", a=[("true", "bool")], b=check_labels)
                c.b.code[-1].x = "cold-key"
                c.fn.cold["cold-key"] = "left"
                for label in ["left", "right"]:
                    c.block(label)
                    c.ret()
                before = [(i, i.b, list(i.b)) for b in c.fn.blocks for i in b.code]
                error = StringIO()
                with redirect_stderr(error), self.assertRaises(SystemExit):
                    c.g.verify(c.fn, False)
                self.assertIn(expected + ", where the operation table has", error.getvalue())
                for instruction, labels, values in before:
                    self.assertIs(instruction.b, labels)
                    self.assertEqual(instruction.b, values)
                self.assertEqual(NOLABELS, [])

    def test_cached_graph_keeps_invalid_metadata_and_missing_cold_diagnostics(self):
        for invalid_metadata in [False, True]:
            with self.subTest(invalid_metadata=invalid_metadata):
                c = Case("invalid_edges", [U])
                c.op("union.tag", "int", a=[("%a0", U)], b=["missing"] if invalid_metadata else [])
                c.op("check", s="message", a=[("true", "bool")], b=["next"])
                c.b.code[-1].x = "cold-key"
                c.block("next")
                c.ret()
                before = [(i.b, list(i.b)) for b in c.fn.blocks for i in b.code]
                error = StringIO()
                with redirect_stderr(error), self.assertRaises(SystemExit):
                    c.g.verify(c.fn, False)
                expected = "union.tag with 1 labels, where the operation table has 0" if invalid_metadata else "a branch to (none for cold-key), which is no block of it"
                self.assertIn(expected, error.getvalue())
                for labels, values in before:
                    self.assertEqual(labels, values)
                self.assertEqual(NOLABELS, [])

    def test_integer_literal_payload_survives_an_unrelated_join(self):
        for tag in ("int", "float"):
            with self.subTest(tag=tag):
                c = Case("literal_join", ["bool"])
                c.g.runtime("pys_ubox")
                c.op("cbr", a=[("%a0", "bool")], b=["left", "right"])
                c.block("left")
                c.op("rt", "%ptr", "ubox", [(str(c.g.utags["int"]), "int"), ("-1", "*T")])
                c.op("br", b=["join"])
                c.block("right")
                c.op("br", b=["join"])
                c.block("join")
                c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), ("-1", "*T")])
                c.ret()
                with redirect_stderr(StringIO()):
                    if tag == "int":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_specialized_list_load_retains_declared_element_type(self):
        for element in ("int", "float"):
            for tag in ("int", "float"):
                with self.subTest(element=element, tag=tag):
                    c = Case("list_load_type", ["list[" + element + "]"])
                    c.g.runtime("pys_ubox")
                    c.op("list.load", "*" + element, a=[("%a0", "list[" + element + "]"), ("0", "int")])
                    value = "%t" + str(c.b.code[-1].r[0])
                    c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (value, "*T")])
                    c.ret()
                    with redirect_stderr(StringIO()):
                        if tag == element:
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)

    def test_generic_list_element_instantiation_cannot_retype_concrete_or_raw_bits(self):
        for source in ("generic", "specialized", "float", "raw"):
            for tag in ("int", "float"):
                with self.subTest(source=source, tag=tag):
                    c = Case("generic_storage_type", ["list[float]", U])
                    c.g.runtime("pys_ubox")
                    c.g.runtime("pys_list_new")
                    c.g.runtime("pys_list_get")
                    slot = Ins("slot", "int", "local")
                    c.fn.n += 1
                    slot.r = [c.fn.n]
                    c.fn.slots.append(slot)
                    address = "%local." + str(slot.r[0])
                    if source == "raw":
                        value = c.op("union.raw", "%slot", a=[("%a1", U)])
                    else:
                        receiver = "%a0" if source == "float" else c.op("rt", "list[T]", "list.new", [("1", "int")])
                        if source == "specialized":
                            c.op("list.load", "*T", a=[(receiver, "list[T]"), ("0", "int")])
                            value = "%t" + str(c.b.code[-1].r[0])
                        else:
                            element = "float" if source == "float" else "T"
                            value = c.op("rt", "*" + element, "list.get", [(receiver, "list[" + element + "]"), ("0", "int")])
                    # Only the generic element is instantiated here. A concrete float
                    # or an opaque union payload cannot be relabelled by this annotation.
                    c.op("mem.store", a=[(address, "&int"), (value, "int")])
                    loaded = c.op("mem.load", "int", a=[(address, "&int")])
                    c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (loaded, "*T")])
                    c.ret()
                    valid = source in ("generic", "specialized") and tag == "int"
                    # The malformed float store still carries float provenance, which the union
                    # proof follows; the value check then rejects the float's slot read as an int.
                    malformed = source == "float" and tag == "float"
                    errors = StringIO()
                    with redirect_stderr(errors):
                        if valid:
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)
                    if malformed:
                        self.assertIn(f"mem.store operand 1 reads {value} as int, but it is *float", errors.getvalue())

    def test_homogeneous_tuple_machine_load_retains_element_contract(self):
        for elements in ("int,int", "float,float", "int,float"):
            for tag in ("int", "float"):
                with self.subTest(elements=elements, tag=tag):
                    c = Case("tuple_machine_type", ["int"])
                    c.g.runtime("pys_alloc")
                    c.g.runtime("pys_ubox")
                    owner = c.op("alloc.fixed", "tuple[" + elements + "]")
                    address = c.op("mach.addr", "%ptr", "int", [(owner, "%ptr"), ("%a0", "int")])
                    value = c.op("mach.load", "int", a=[(address, "%ptr")])
                    c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (value, "*T")])
                    c.ret()
                    with redirect_stderr(StringIO()):
                        if elements == tag + "," + tag:
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)

    def test_tuple_slot_union_reads_take_the_declared_members(self):
        # A tuple[X, ...] (or a fixed tuple of X items) read through an indexed machine slot
        # holds a box of X, whose members an exhaustive narrowing proves, else branch too. A
        # tuple without one union item type, an unguarded read, or a narrowing that leaves two
        # members (W's) proves nothing. (X has no int member: an unseeded slot's int domain then
        # proves no branch by coinciding with one.)
        x = "union[float,str]"
        for owner in ("vtuple[" + x + "]", "tuple[" + x + "," + x + "]", "opt[vtuple[" + x + "]]", "tuple[" + x + ",int]", "vtuple[" + W + "]"):
            for guarded in (True, False):
                with self.subTest(owner=owner, guarded=guarded):
                    item = W if W in owner else x
                    c = Case("tuple_slot_union", [owner, "int"])
                    # (gen_seq_item's address: a runtime-length tuple's item past its length word and
                    # identity companion pointer, runtime.c's VTuple)
                    index = c.op("scalar.bin", "int", "add", [("%a1", "int"), ("2", "int")]) if "vtuple[" in owner else "%a1"
                    address = c.op("mach.addr", "%ptr", "int", [("%a0", "%ptr"), (index, "int")])
                    bits = c.op("mach.load", "int", a=[(address, "%ptr")])
                    value = c.op("slot.unpack", item, a=[(bits, "%slot")])
                    if guarded:
                        c.guard(value=value, member="float", typ=item)
                        c.block("hit")
                        c.payload(value=value, member="float", typ=item)
                        c.ret()
                        c.block("miss")
                        c.payload(value=value, member="str", typ=item)
                        c.ret()
                    else:
                        c.payload(value=value, member="str", typ=item)
                        c.ret()
                    valid = guarded and owner in ("vtuple[" + x + "]", "tuple[" + x + "," + x + "]", "opt[vtuple[" + x + "]]")
                    with redirect_stderr(StringIO()):
                        if valid:
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)

    def test_tuple_slot_union_reads_need_item_addresses(self):
        # Only an item's slot holds a box of the items' union: not a runtime-length tuple's length
        # word or identity companion pointer (index 0 or 1, or an index not past both as
        # gen_seq_item's index + 2 is), nor bytes, nor a literal index past a fixed tuple's items.
        # The first of each group is the valid control.
        x = "union[float,str]"
        vt, ft = "vtuple[" + x + "]", "tuple[" + x + "," + x + "]"
        cases = [(vt, "int", ["%a1", "2"], True), (vt, "int", None, False), (vt, "int", ["0"], False), (vt, "int", ["1"], False),
                 (vt, "int", ["-1", "2"], False), (vt, "int", ["%a1", "1"], False), (vt, "%byte", ["%a1", "2"], False),
                 (ft, "int", ["1"], True), (ft, "int", ["2"], False), (ft, "%byte", ["1"], False), (ft, "int", ["-1"], False)]
        for owner, stride, index, valid in cases:
            with self.subTest(owner=owner, stride=stride, index=index):
                c = Case("tuple_item_address", [owner, "int"])
                if index is None:
                    at = "%a1"
                elif len(index) == 2:
                    at = c.op("scalar.bin", "int", "add", [(index[0], "int"), (index[1], "int")])
                else:
                    at = index[0]
                address = c.op("mach.addr", "%ptr", stride, [("%a0", "%ptr"), (at, "int")])
                bits = c.op("mach.load", "int", a=[(address, "%ptr")])
                value = c.op("slot.unpack", x, a=[(bits, "%slot")])
                c.guard(value=value, member="float", typ=x)
                c.block("hit")
                c.payload(value=value, member="float", typ=x)
                c.ret()
                c.block("miss")
                c.payload(value=value, member="str", typ=x)
                c.ret()
                with redirect_stderr(StringIO()):
                    if valid:
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_runtime_tuple_item_reads_take_the_declared_members(self):
        # pys_vtuple_get's item of a tuple[X, ...] (xs[i]) holds a box of X, whose members an
        # exhaustive narrowing proves, else branch too; not that of a tuple of W items narrowed
        # as X, nor an int read of another runtime function
        x = "union[float,str]"
        for owner, fn, valid in (("vtuple[" + x + "]", "vtuple.get", True), ("opt[vtuple[" + x + "]]", "vtuple.get", True),
                                 ("vtuple[" + W + "]", "vtuple.get", False), ("vtuple[" + x + "]", "dyn.index_bound", False)):
            with self.subTest(owner=owner, fn=fn):
                c = Case("runtime_tuple_item", [owner, "int"])
                c.g.runtime("pys_" + fn.replace(".", "_"))
                bits = c.op("rt", "int", fn, [("%a0", "%ptr"), ("%a1", "int")])
                item = W if W in owner else x
                value = c.op("slot.unpack", item, a=[(bits, "%slot")])
                c.guard(value=value, member="float", typ=item)
                c.block("hit")
                c.payload(value=value, member="float", typ=item)
                c.ret()
                c.block("miss")
                c.payload(value=value, member="str", typ=item)
                c.ret()
                with redirect_stderr(StringIO()):
                    if valid:
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_tuple_slot_union_reads_take_the_storage_declaration(self):
        # A tuple loaded from storage declared tuple[W, W] holds W items, whatever the load's own
        # annotation says (tuple[X, X], narrower): its items' float test leaves int and str, so
        # the else branch's str payload is not proved. The control's storage is declared X's.
        x = "union[float,str]"
        for storage, valid in (("&tuple[" + x + "," + x + "]", True), ("&tuple[" + W + "," + W + "]", False)):
            with self.subTest(storage=storage):
                c = Case("tuple_slot_storage", [storage])
                owner = c.op("mem.load", "tuple[" + x + "," + x + "]", a=[("%a0", "&tuple[" + x + "," + x + "]")])
                address = c.op("mach.addr", "%ptr", "int", [(owner, "%ptr"), ("0", "int")])
                bits = c.op("mach.load", "int", a=[(address, "%ptr")])
                value = c.op("slot.unpack", x, a=[(bits, "%slot")])
                c.guard(value=value, member="float", typ=x)
                c.block("hit")
                c.payload(value=value, member="float", typ=x)
                c.ret()
                c.block("miss")
                c.payload(value=value, member="str", typ=x)
                c.ret()
                with redirect_stderr(StringIO()):
                    if valid:
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_tuple_slot_union_reads_follow_transports(self):
        # A tuple that a select, a slot.pack and slot.unpack, or a phi passes on holds the items
        # that its operands declare, whatever the transport's own annotation says (tuple[X, X],
        # narrower): from storage declared tuple[W, W], the float test leaves int and str, so the
        # else branch's str payload is not proved. Each control's storage is declared X's, and
        # None (a select's other operand) has no items to constrain.
        x = "union[float,str]"
        tx = "tuple[" + x + "," + x + "]"
        for transport in ("select", "select None", "pack", "phi"):
            for storage, valid in (("&" + tx, True), ("&tuple[" + W + "," + W + "]", False)):
                with self.subTest(transport=transport, storage=storage):
                    c = Case("tuple_slot_transport", [storage, "bool"])
                    loaded = c.op("mem.load", storage[1:], a=[("%a0", storage)])
                    if transport.startswith("select"):
                        # (the operands' own annotations match the result's, as the IR check asks)
                        t = "opt[" + tx + "]" if transport == "select None" else tx
                        other = "null" if transport == "select None" else loaded
                        owner = c.op("select", t, a=[("%a1", "bool"), (loaded, t), (other, t)])
                    elif transport == "pack":
                        packed = c.op("slot.pack", "%slot", a=[(loaded, tx)])
                        owner = c.op("slot.unpack", tx, a=[(packed, "%slot")])
                    else:
                        c.op("cbr", a=[("%a1", "bool")], b=["left", "right"])
                        c.block("left")
                        c.op("br", b=["join"])
                        c.block("right")
                        c.op("br", b=["join"])
                        c.block("join")
                        owner = c.op("phi", tx, a=[(loaded, tx), (loaded, tx)], b=["left", "right"])
                    address = c.op("mach.addr", "%ptr", "int", [(owner, "%ptr"), ("0", "int")])
                    bits = c.op("mach.load", "int", a=[(address, "%ptr")])
                    value = c.op("slot.unpack", x, a=[(bits, "%slot")])
                    c.guard(value=value, member="float", typ=x)
                    c.block("hit")
                    c.payload(value=value, member="float", typ=x)
                    c.ret()
                    c.block("miss")
                    c.payload(value=value, member="str", typ=x)
                    c.ret()
                    with redirect_stderr(StringIO()):
                        if valid:
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)

    def test_optional_runtime_tuple_length_read_is_no_tag_read(self):
        # The length word of a tuple[T, ...] | None, read without a null test in a function that
        # also narrows a union, is no union tag read; an optional union's machine read (its tag)
        # still needs a nonnull proof.
        for source in ("opt[vtuple[str]]", "opt[" + U + "]"):
            with self.subTest(source=source):
                c = Case("optional_length", [U, source])
                c.guard()
                c.block("hit")
                c.payload()
                c.op("mach.load", "int", a=[("%a1", "%ptr")])
                c.finish_pair()
                with redirect_stderr(StringIO()):
                    if source.startswith("opt[vtuple["):
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_numeric_parser_small_and_large_bounds_agree(self):
        numbers = ("", "0", "00", "01", "9", "10", "99999", "100000", "262143",
                   "262144", "262145", "999999", "1000000", "9999999",
                   "9223372036854775807", "9223372036854775808", "9" * 100,
                   "+1", "-1", "0x1", "1x", "12345x", "123456x", "١", "１")
        for prefix in ("", "%t"):
            for limit in (-1, 0, 1, 9, 10, 262144, 999999, 1000000, 2 ** 63 - 1):
                for number in numbers:
                    with self.subTest(prefix=prefix, limit=limit, number=number):
                        canonical = (number.isascii() and number.isdecimal()
                                     and (number == "0" or not number.startswith("0")))
                        expected = int(number) if canonical and int(number) <= limit else -1
                        self.assertEqual(proof_number(prefix + number, len(prefix), limit), expected)

    def test_numeric_parser_single_character_contract(self):
        for prefix in ("", "%a", "%t"):
            for limit in (-1, 0, 4, 9, 262144):
                for character in [chr(n) for n in range(128)] + ["٠", "１", "²", "😀"]:
                    with self.subTest(prefix=prefix, limit=limit, character=character):
                        expected = (int(character) if "0" <= character <= "9"
                                    and int(character) <= limit else -1)
                        self.assertEqual(proof_number(prefix + character, len(prefix), limit), expected)

    def test_numeric_metadata_requires_exact_canonical_names(self):
        for source in ("%a00", "%a+0", "%a-0", "%a٠", "%a０", "%a0x",
                       "%a9223372036854775808", "%a" + "9" * 200):
            with self.subTest(source=source):
                c = basic("noncanonical_parameter", "int")
                for b in c.fn.blocks:
                    for i in b.code:
                        for a in i.a:
                            if a.v == "%a0":
                                a.v = source
                self.assertFalse(simple_union_proof(c.fn, c.g.utags))
        for suffix in ("01", "+1", "-1", "١", "１", "1x", "9" * 200):
            with self.subTest(suffix=suffix):
                c = basic("noncanonical_temporary", "int")
                c.fn.blocks[0].code[1].a[0].v = "%t" + suffix
                self.assertFalse(simple_union_proof(c.fn, c.g.utags))
        # Temporary zero and parameter zero are independent canonical names.
        c = basic("zero_namespaces", "int")
        c.fn.blocks[0].code[0].r = [0]
        c.fn.blocks[0].code[1].a[0].v = "%t0"
        c.fn.ps = [1, 0, 3, 2]
        self.assertTrue(simple_union_proof(c.fn, c.g.utags))

    def test_numeric_metadata_bounds_and_collisions_fall_back(self):
        for number in (-1, 262145, 10 ** 100):
            with self.subTest(number=number):
                c = basic("metadata_size_bound", "int")
                c.fn.n = number
                self.assertFalse(simple_union_proof(c.fn, c.g.utags))
        c = basic("sparse_metadata", "int")
        c.fn.n = 262144
        self.assertFalse(simple_union_proof(c.fn, c.g.utags))
        for number in (-1, 999, 2):
            with self.subTest(result=number):
                c = basic("invalid_or_duplicate_result", "int")
                c.fn.blocks[0].code[0].r = [number]
                self.assertFalse(simple_union_proof(c.fn, c.g.utags))
        c = basic("slot_temporary_collision", "int")
        slot = Ins("slot", U, "local")
        slot.r = [1]
        c.fn.slots = [slot]
        self.assertFalse(simple_union_proof(c.fn, c.g.utags))

    def test_fast_proof_requires_an_immutable_private_slot(self):
        for mode in ("immutable", "store", "escape", "alias", "optional", "before_init", "scalar_load"):
            with self.subTest(mode=mode):
                typ = "opt[" + U + "]" if mode == "optional" else U
                c = Case("private_slot_" + mode, [U, U, "%ptr"])
                slot = Ins("slot", typ, "local")
                c.fn.n += 1
                slot.r = [c.fn.n]
                c.fn.slots.append(slot)
                address = "%local." + str(slot.r[0])
                if mode == "before_init":
                    c.op("mem.load", U, a=[(address, "&" + U)])
                c.op("mem.store", a=[(address, "&" + typ), ("null" if mode == "optional" else "%a0", typ)])
                value = c.op("mem.load", "int" if mode == "scalar_load" else U,
                             a=[(address, "&int" if mode == "scalar_load" else "&" + U)])
                c.guard(value)
                c.block("hit")
                if mode == "store":
                    c.op("mem.store", a=[(address, "&" + U), ("%a1", U)])
                elif mode == "escape":
                    c.op("icall", "None", a=[("%a2", "%ptr"), (address, "&" + U)])
                elif mode == "alias":
                    alias = c.op("mach.addr", "%ptr", "%ptr", [(address, "%ptr"), ("0", "int")])
                    c.op("mach.store", a=[(alias, "%ptr"), ("%a1", U)])
                value = c.op("mem.load", U, a=[(address, "&" + U)])
                c.payload(value)
                c.finish_pair()
                self.assertEqual(simple_union_proof(c.fn, c.g.utags), mode == "immutable")
                # Initialization and SSA machine types have their own contracts; the
                # shortcut must defer them without claiming a stronger general check.
                if mode not in ("before_init", "scalar_load"):
                    with redirect_stderr(StringIO()):
                        if mode == "immutable":
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)

    def test_fast_proof_rejects_payload_address_escapes_and_reinterpretation(self):
        for mode in ("address_load", "address_call", "direct", "pack", "select"):
            with self.subTest(mode=mode):
                c = Case("payload_escape_" + mode)
                c.guard()
                c.block("hit")
                bits = c.op("union.payload", "%slot", "int", [("%a0", U)])
                address = "%t" + str(c.b.code[-1].r[0])
                if mode == "address_load":
                    c.op("mach.load", "float", a=[(address, "%ptr")])
                elif mode == "address_call":
                    c.op("icall", "None", a=[("%a3", "%ptr"), (address, "%ptr")])
                else:
                    if mode == "pack":
                        bits = c.op("slot.pack", "%slot", a=[(bits, "float")])
                    elif mode == "select":
                        bits = c.op("select", "%slot", a=[("true", "bool"), (bits, "%slot"), ("0", "%slot")])
                    c.op("slot.unpack", "float", a=[(bits, "%slot")])
                c.finish_pair()
                self.assertFalse(simple_union_proof(c.fn, c.g.utags))
                with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                    c.g.verify(c.fn, False)

    def test_fast_proof_defers_saved_conditions_and_loop_joins(self):
        for loop in (False, True):
            with self.subTest(loop=loop):
                c = Case("saved_condition_loop" if loop else "saved_condition_diamond", [U, "bool"])
                tag = c.op("union.tag", "int", a=[("%a0", U)])
                condition = c.op("num.cmp", "bool", "==", [(tag, "int"), (str(c.g.utags["int"]), "int")])
                if loop:
                    c.op("br", b=["loop"])
                    c.block("loop")
                    c.op("cbr", a=[("%a1", "bool")], b=["loop", "join"])
                else:
                    c.op("cbr", a=[("%a1", "bool")], b=["left", "right"])
                    for label in ("left", "right"):
                        c.block(label)
                        c.op("br", b=["join"])
                c.block("join")
                c.op("cbr", a=[(condition, "bool")], b=["hit", "miss"])
                c.block("hit")
                c.payload()
                c.finish_pair()
                self.assertFalse(simple_union_proof(c.fn, c.g.utags))
                c.g.verify(c.fn, False)

    def test_fast_proof_uses_closed_nonnullable_declarations(self):
        c = Case("nullable_member_hidden_by_operand", ["union[int,float,None]"])
        c.op("union.tag", "int", a=[("%a0", U)])
        c.ret()
        self.assertFalse(simple_union_proof(c.fn, c.g.utags))
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            c.g.verify(c.fn, False)

    def test_fast_proof_does_not_infer_integer_tests_from_float_metadata(self):
        c = basic("tag_comparison_float_metadata", "good")
        comparison = c.fn.blocks[0].code[1]
        for operand in comparison.a:
            operand.t = "float"
        self.assertFalse(simple_union_proof(c.fn, c.g.utags))

    def test_standalone_tag_read_requires_a_nonnull_source(self):
        optional = "opt[" + U + "]"
        for typ, guard in ((U, ""), (optional, ""), (optional, "!="), (optional, "==")):
            with self.subTest(typ=typ, guard=guard):
                c = Case("standalone_tag", [typ])
                if guard:
                    condition = c.op("ptr.cmp", "bool", guard, [("%a0", typ), ("null", "None")])
                    c.op("cbr", a=[(condition, "bool")], b=["read", "exit"])
                    c.block("read")
                # The operand annotation cannot erase None from the parameter's type.
                c.op("union.tag", "int", a=[("%a0", U)])
                c.ret()
                if guard:
                    c.block("exit")
                    c.ret()
                errors = StringIO()
                with redirect_stderr(errors):
                    if typ == U or guard == "!=":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)
                        self.assertIn("union.tag needs a nonnull proof", errors.getvalue())

    def test_implicit_null_domain_of_reference_union_boxes(self):
        for typ, nullable in (("union[Left,Right]", True), ("union[Left,int]", True),
                              ("union[_pystachy_complex$complex,Left]", True),
                              ("union[_pystachy_complex$complex,int]", False),
                              ("union[Left,file]", True), ("union[file,int]", False), (U, False)):
            for guarded in (False, True):
                for machine in (False, True):
                    with self.subTest(typ=typ, guarded=guarded, machine=machine):
                        c = Case("reference_union_box", [typ])
                        for cls in ("Left", "Right", "_pystachy_complex$complex"):
                            c.g.classes[cls] = ClassInfo(cls, Node("class", cls, 1))
                        if guarded:
                            nonnull = c.op("ptr.cmp", "bool", "!=", [("%a0", typ), ("null", "None")])
                            c.op("cbr", a=[(nonnull, "bool")], b=["read", "exit"])
                            c.block("read")
                        c.op("mach.load" if machine else "union.tag", "int",
                             a=[("%a0", "%ptr" if machine else typ)])
                        c.ret()
                        if guarded:
                            c.block("exit")
                            c.ret()
                        if nullable and not guarded:
                            errors = StringIO()
                            with redirect_stderr(errors), self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)
                            self.assertIn("needs a nonnull proof for %a0", errors.getvalue())
                        else:
                            c.g.verify(c.fn, False)

    def test_standalone_box_requires_matching_tag_and_payload(self):
        for tag in ("float", "int"):
            with self.subTest(tag=tag):
                c = Case("standalone_box", ["float"])
                c.g.runtime("pys_ubox")
                bits = c.op("slot.pack", "%slot", a=[("%a0", "float")])
                c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (bits, "*T")])
                c.ret()
                errors = StringIO()
                with redirect_stderr(errors):
                    if tag == "float":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)
                        self.assertIn("ubox needs matching tag and payload provenance", errors.getvalue())

    def test_length_box_requires_owner_and_integer_tag(self):
        # Only a proved header at offset zero supplies an int payload. A fixed tuple
        # starts with its first item; a list uses its own typed IR operations.
        owners = ["bytes", "str", "dict[str,int]", "set[int]", "frozenset[str]", "aset[int]", "vtuple[int]"]
        cases = [(owner, "int", False, True) for owner in owners]
        cases += [(owner, "float", False, False) for owner in owners]
        cases += [(owner, "int", True, False) for owner in owners]
        cases += [("opt[" + owner + "]", "int", False, False) for owner in owners]
        cases += [(owner, "int", False, False) for owner in ["%ptr", "list[int]", "tuple[int,str]"]]
        for owner, tag, offset, valid in cases:
            with self.subTest(owner=owner, tag=tag, offset=offset):
                c = Case("length_box", [owner])
                c.g.runtime("pys_ubox")
                addr = c.op("mach.addr", "%ptr", "int", [("%a0", "%ptr"), ("1", "int")]) if offset else "%a0"
                value = c.op("mach.load", "int", a=[(addr, "%ptr")])
                c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (value, "*T")])
                c.ret()
                if valid:
                    c.g.verify(c.fn, False)
                else:
                    errors = StringIO()
                    with redirect_stderr(errors), self.assertRaises(SystemExit):
                        c.g.verify(c.fn, False)
                    message = ("mach.load needs a nonnull proof" if owner.startswith("opt[") and owner != "opt[vtuple[int]]"
                               else "ubox needs matching tag and payload provenance")
                    self.assertIn(message, errors.getvalue())

    def test_optional_int_box_supplies_its_int_under_a_none_guard(self):
        # An int | None's box holds the int at offset zero, and Gen.ubox boxes that word into a
        # union as it is (#2255). Only the box's declaration and a None test on the way supply
        # the int payload: no other owner's word, no other offset, tag or branch does. (A str's
        # first word is its length: test_length_box_requires_owner_and_integer_tag.)
        U3 = "opt[" + U + "]"
        cases = [("opt[int]", "int", "!=", False, False, "")]
        cases += [("opt[int]", "int", "!=", False, True, "")]
        cases += [("opt[int]", "int", "", False, False, "mach.load needs a nonnull proof")]
        cases += [("opt[int]", "int", "==", False, False, "mach.load needs a nonnull proof")]
        cases += [("opt[int]", "float", "!=", False, False, "ubox needs matching tag and payload provenance")]
        cases += [("opt[int]", "int", "!=", True, False, "ubox needs matching tag and payload provenance")]
        cases += [(owner, "int", "!=", False, False, "ubox needs matching tag and payload provenance")
                  for owner in ("opt[float]", "opt[bool]", U3, "opt[list[int]]")]
        for owner, tag, guard, offset, loaded, message in cases:
            with self.subTest(owner=owner, tag=tag, guard=guard, offset=offset, loaded=loaded):
                c = Case("optional_int_box", ["&" + owner if loaded else owner])
                c.g.runtime("pys_ubox")
                value = c.op("mem.load", owner, a=[("%a0", "&" + owner)]) if loaded else "%a0"
                if guard:
                    condition = c.op("ptr.cmp", "bool", guard, [(value, owner), ("null", "None")])
                    c.op("cbr", a=[(condition, "bool")], b=["read", "exit"])
                    c.block("read")
                addr = c.op("mach.addr", "%ptr", "int", [(value, "%ptr"), ("1", "int")]) if offset else value
                word = c.op("mach.load", "int", a=[(addr, "%ptr")])
                c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (word, "*int")])
                c.ret()
                if guard:
                    c.block("exit")
                    c.ret()
                errors = StringIO()
                with redirect_stderr(errors):
                    if message == "":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)
                        self.assertIn(message, errors.getvalue())

    def test_tuple_store_takes_the_payload_of_its_items_member(self):
        # A fixed tuple's item slot is the item's packed slot, *T, and a union's payload is one
        # where its tag was tested for the member T (#1360: (x, x) of an int | str narrowed to
        # int). Another member's payload is no item, nor is one read where no test of the tag
        # leads; a payload that claims no type (%slot) is no packed slot of the item's.
        for item, member, typed, guarded, message in (
                ("int", "int", True, True, ""), ("float", "float", True, True, ""),
                ("int", "int", False, True, "tuple.store operand 1 reads %t4 as *int, but it is %slot"),
                ("int", "float", False, True, "tuple.store interprets payload %t4 as int without its tag proof"),
                ("float", "int", False, True, "tuple.store interprets payload %t4 as float without its tag proof"),
                ("int", "int", True, False, "union.payload needs tag int for %a0"),
                ("float", "float", True, False, "union.payload needs tag float for %a0")):
            with self.subTest(item=item, member=member, typed=typed, guarded=guarded):
                c = Case("tuple_store_payload")
                c.g.runtime("pys_alloc")
                if guarded:
                    c.guard(member=member)
                    c.block("hit")
                bits = c.op("union.payload", "*" + member if typed else "%slot", member, [("%a0", U)])
                owner = c.op("alloc.fixed", "tuple[" + item + "," + item + "]")
                c.op("tuple.store", s=item, a=[(owner, "tuple[" + item + "," + item + "]"), (bits, "*" + item)])
                c.ret()
                if guarded:
                    c.block("miss")
                    c.ret()
                errors = StringIO()
                with redirect_stderr(errors):
                    if message == "":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)
                        self.assertIn(message, errors.getvalue())

    def test_yielded_payload_is_read_as_the_generator_element_type(self):
        # (gen_slots passes an int member's payload register itself, as the %slot word yielded)
        for element, member in (("int", "int"), ("float", "int"), ("int", "float")):
            with self.subTest(element=element, member=member):
                c = Case("generator_yield")
                c.fn.f.ret = "gen[" + element + "]"
                c.fn.coro = True
                c.op("gen.start", a=[(c.g.sconst("generator_yield"), "str")], b=["body"])
                c.block("body")
                c.guard(member=member)
                c.block("hit")
                bits = c.op("union.payload", "%slot", member, [("%a0", U)])
                c.op("gen.yield", a=[(bits, "%slot")], b=["after"])
                c.block("after")
                c.op("gen.ret")
                c.block("miss")
                c.op("gen.ret")
                errors = StringIO()
                with redirect_stderr(errors):
                    if element == member:
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)
                        self.assertIn("gen.yield interprets payload", errors.getvalue())

    def test_hidden_global_box_uses_declared_storage_after_calls(self):
        for declared in ("int", "float", ""):
            for tag in ("int", "float"):
                with self.subTest(declared=declared, tag=tag):
                    c = Case("hidden_default_box", ["%ptr"])
                    c.g.runtime("pys_ubox")
                    if declared:
                        c.g.global_var("@d.default", declared)
                    c.op("icall", "None", a=[("%a0", "%ptr")])
                    # The load's annotation alone cannot prove the stored scalar kind.
                    value = c.op("mach.load", "int", a=[("@d.default", "%ptr")])
                    c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (value, "*T")])
                    c.ret()
                    errors = StringIO()
                    with redirect_stderr(errors):
                        if declared == tag:
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)
                            self.assertIn("ubox needs matching tag and payload provenance", errors.getvalue())

    def test_machine_tag_read_requires_a_nonnull_source(self):
        optional = "opt[" + U + "]"
        for loaded in (False, True):
            for guard in ("", "!=", "=="):
                for payload in (False, True):
                    with self.subTest(loaded=loaded, guard=guard, payload=payload):
                        # The unrelated nonoptional parameter must not hide this read
                        # from a shortcut that recognizes only immutable union sources.
                        c = Case("nullable_machine_tag", ["&" + optional if loaded else optional, U])
                        value = c.op("mem.load", optional, a=[("%a0", "&" + optional)]) if loaded else "%a0"
                        if guard:
                            condition = c.op("ptr.cmp", "bool", guard, [(value, optional), ("null", "None")])
                            c.op("cbr", a=[(condition, "bool")], b=["read", "exit"])
                            c.block("read")
                        if payload:
                            c.guard(value, machine=True, no="exit")
                            c.block("hit")
                            c.payload(value)
                        else:
                            c.op("mach.load", "int", a=[(value, "%ptr")])
                        c.ret()
                        if guard or payload:
                            c.block("exit")
                            c.ret()
                        errors = StringIO()
                        with redirect_stderr(errors):
                            if guard == "!=":
                                c.g.verify(c.fn, False)
                            else:
                                with self.assertRaises(SystemExit):
                                    c.g.verify(c.fn, False)
                                self.assertIn("mach.load needs a nonnull proof", errors.getvalue())

    def test_unrelated_machine_integer_read_does_not_start_union_proof(self):
        c = Case("unrelated_machine_read", [U, "%ptr"])
        c.op("mach.load", "int", a=[("%a1", "%ptr")])
        c.ret()
        with patch("src.pystachy_compiler.ircheck.UnionProof", side_effect=AssertionError("unrelated memory read")):
            c.g.verify(c.fn, False)

    def test_completed_guards_do_not_accumulate_live_proof_facts(self):
        for count in (20, 100):
            with self.subTest(count=count):
                c = Case("sequential_guards", [U])
                for n in range(count):
                    hit, miss, join = "hit" + str(n), "miss" + str(n), "join" + str(n)
                    c.guard(yes=hit, no=miss)
                    c.block(hit)
                    c.payload(member="int")
                    c.op("br", b=[join])
                    c.block(miss)
                    c.payload(member="float")
                    c.op("br", b=[join])
                    c.block(join)
                c.ret()
                sizes = []
                retain = UnionState.retain

                def observe(state, values, retain=retain, sizes=sizes):
                    retain(state, values)
                    sizes.append(len(state.d))

                with patch.object(UnionState, "retain", observe):
                    proof = UnionProof(c.fn, c.g.utags)
                    proof.run()
                    self.assertEqual(proof.bad, [])
                self.assertTrue(simple_union_proof(c.fn, c.g.utags))
                with patch.object(UnionProof, "__init__", side_effect=AssertionError("general solver")):
                    c.g.verify(c.fn, False)
                self.assertTrue(sizes)
                self.assertLess(max(sizes), 16)

    def test_select_between_none_and_a_fresh_box_carries_its_member(self):
        # Gen.ubox boxes an object that may be None as select(obj is None, null, ubox(obj)), of the
        # union's type, whatever its condition says of the object. Its member reaches a later
        # guarded read; a pointer of unknown provenance in its place, or a read with no None
        # test, does not.
        mixed = "union[Item,int]"
        for mode, accepted, message in (("box", True, ""), ("optional-box", True, ""),
                                        ("unknown", False, "union.payload needs tag int"),
                                        ("wrong-member", False, "union.payload needs tag Item"),
                                        ("unguarded", False, "union.tag needs a nonnull proof")):
            with self.subTest(mode=mode):
                c = Case("boxed_object_" + mode.replace("-", "_"), ["Item", "int", "bool", "%ptr"])
                c.g.classes["Item"] = ClassInfo("Item", Node("class", "Item", 1))
                c.g.utag("Item")
                c.g.runtime("pys_ubox")
                c.g.runtime("pys_ubox_opt")
                c.op("cbr", a=[("%a2", "bool")], b=["object", "number"])
                c.block("object")
                bits = c.op("slot.pack", "%slot", a=[("%a0", "Item")])
                if mode == "optional-box":
                    raw = c.op("rt", "%ptr", "ubox_opt", [(str(c.g.utags["Item"]), "int"), ("%a0", "%ptr"), ("0", "int")])
                    box = c.op("cast", mixed, "bits", [(raw, "%ptr")])  # (its word, read as the union: Gen.settle)
                else:
                    box = c.op("rt", mixed, "ubox", [(str(c.g.utags["Item"]), "int"), (bits, "*T")])
                absent = c.op("ptr.cmp", "bool", "==", [("%a0", "Item"), ("null", "None")])
                chosen = c.op("select", mixed, a=[(absent, "bool"), ("null", mixed), ("%a3" if mode == "unknown" else box, mixed)])
                c.op("br", b=["join"])
                c.block("number")
                number = c.op("rt", mixed, "ubox", [(str(c.g.utags["int"]), "int"), ("%a1", "*T")])
                c.op("br", b=["join"])
                c.block("join")
                value = c.op("phi", mixed, a=[(chosen, mixed), (number, mixed)], b=["object", "number"])
                if mode != "unguarded":
                    none = c.op("ptr.cmp", "bool", "==", [(value, mixed), ("null", "None")])
                    c.op("cbr", a=[(none, "bool")], b=["miss", "some"])
                    c.block("some")
                c.guard(value, "Item", yes="miss", no="hit", typ=mixed)
                c.block("hit")
                c.payload(value, "Item" if mode == "wrong-member" else "int", typ=mixed)
                c.finish_pair()
                errors = StringIO()
                with redirect_stderr(errors):
                    if accepted:
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)
                        self.assertIn(message, errors.getvalue())

    def test_nullable_condition_survives_an_unrelated_join(self):
        for loop in (False, True):
            for pred in ("!=", "=="):
                with self.subTest(loop=loop, pred=pred):
                    optional = "opt[" + U + "]"
                    c = Case("saved_null_test", [optional, "bool"])
                    condition = c.op("ptr.cmp", "bool", pred, [("%a0", optional), ("null", "None")])
                    if loop:
                        c.op("br", b=["loop"])
                        c.block("loop")
                        c.op("cbr", a=[("%a1", "bool")], b=["loop", "join"])
                    else:
                        c.op("cbr", a=[("%a1", "bool")], b=["left", "right"])
                        for label in ("left", "right"):
                            c.block(label)
                            c.op("br", b=["join"])
                    c.block("join")
                    c.op("cbr", a=[(condition, "bool")], b=["nonnull", "exit"])
                    c.block("nonnull")
                    c.guard(no="exit")
                    c.block("hit")
                    c.payload()
                    c.ret()
                    c.block("exit")
                    c.ret()
                    with redirect_stderr(StringIO()):
                        if pred == "!=":
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)

    def test_only_raising_calls_contribute_handler_edges(self):
        for raises in (False, True):
            with self.subTest(raises=raises):
                c = Case("handler_effects")
                c.b.handler = "handler"
                if raises:
                    c.op("icall", "None", a=[("%a3", "%ptr")])
                else:
                    c.g.runtime("pys_alloc")
                    c.op("rt", "%ptr", "alloc", [("8", "int")])
                c.guard(no="exit")
                c.block("hit")
                c.b.handler = "handler"
                c.op("icall", "None", a=[("%a3", "%ptr")])
                c.ret()
                c.block("handler")
                c.payload()
                c.ret()
                c.block("exit")
                c.ret()
                with redirect_stderr(StringIO()):
                    if raises:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)
                    else:
                        c.g.verify(c.fn, False)

    def test_fresh_float_phi_keeps_its_native_payload_type(self):
        for tag in ("float", "int"):
            with self.subTest(tag=tag):
                c = Case("fresh_float_phi", [U, "float", "float", "bool"])
                c.g.runtime("pys_ubox")
                c.op("union.raw", "%slot", a=[("%a0", U)])
                c.op("cbr", a=[("%a3", "bool")], b=["left", "right"])
                c.block("left")
                c.op("br", b=["join"])
                c.block("right")
                c.op("br", b=["join"])
                c.block("join")
                value = c.op("phi", "float", a=[("%a1", "float"), ("%a2", "float")], b=["left", "right"])
                bits = c.op("slot.pack", "%slot", a=[(value, "float")])
                c.op("rt", "%ptr", "ubox", [(str(c.g.utags[tag]), "int"), (bits, "*T")])
                c.ret()
                with redirect_stderr(StringIO()):
                    if tag == "float":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_short_circuit_phi_keeps_the_taken_boolean_value(self):
        for bypass in ("false", "true"):
            with self.subTest(bypass=bypass):
                c = Case("short_circuit", [U])
                c.guard(yes="hit", no="miss")
                condition = c.fn.blocks[0].code[-1].a[0].v
                c.block("hit")
                c.op("br", b=["join"])
                c.block("miss")
                c.op("br", b=["join"])
                c.block("join")
                value = c.op("phi", "bool", a=[(condition, "bool"), (bypass, "bool")], b=["hit", "miss"])
                c.op("cbr", a=[(value, "bool")], b=["read", "exit"])
                c.block("read")
                c.payload()
                c.ret()
                c.block("exit")
                c.ret()
                with redirect_stderr(StringIO()):
                    if bypass == "false":
                        c.g.verify(c.fn, False)
                    else:
                        with self.assertRaises(SystemExit):
                            c.g.verify(c.fn, False)

    def test_loop_boolean_phi_does_not_restore_previous_value_facts(self):
        for pred in ("==", "!="):
            for paired in (False, True):
                with self.subTest(predicate=pred, paired=paired):
                    c = Case("saved_loop_condition", [U, U])
                    tag = c.op("union.tag", "int", a=[("%a0", U)])
                    initial = c.op("num.cmp", "bool", pred,
                                   [(tag, "int"), (str(c.g.utags["int"]), "int")])
                    c.op("br", b=["loop"])
                    c.block("loop")
                    value = c.op("phi", U, a=[("%a0", U), ("%a1", U)],
                                 b=["entry", "body"])
                    condition = c.op("phi", "bool", a=[(initial, "bool"), ("next", "bool")],
                                     b=["entry", "body"])
                    saved = c.b.code[-1]
                    c.op("cbr", a=[(condition, "bool")],
                         b=["body", "done"] if pred == "==" else ["done", "body"])
                    c.block("body")
                    c.payload(value)
                    # A saved test of the old value cannot guard the next one.
                    # A condition paired with the incoming value can do so.
                    tag = c.op("union.tag", "int", a=[("%a1" if paired else value, U)])
                    following = c.op("num.cmp", "bool", pred,
                                     [(tag, "int"), (str(c.g.utags["int"]), "int")])
                    saved.a[1].v = following
                    c.op("br", b=["loop"])
                    c.block("done")
                    c.ret()
                    proof = UnionProof(c.fn, c.g.utags)
                    proof.run()
                    self.assertEqual(bool(proof.bad), not paired)
                    with redirect_stderr(StringIO()):
                        if paired:
                            c.g.verify(c.fn, False)
                        else:
                            with self.assertRaises(SystemExit):
                                c.g.verify(c.fn, False)

    def test_tag_domains_have_no_machine_word_limit(self):
        c = basic("many_tags", "good")
        for n in range(100):
            c.g.utag("Member" + str(n))
        c.g.verify(c.fn, False)

    def test_guard_and_raw_copy_controls(self):
        for expected, case in cases:
            with self.subTest(case=case.fn.f.name):
                errors = StringIO()
                with redirect_stderr(errors):
                    if expected:
                        case.g.verify(case.fn, False)
                    else:
                        self.assertFalse(simple_union_proof(case.fn, case.g.utags))
                        with self.assertRaises(SystemExit):
                            case.g.verify(case.fn, False)
                        self.assertRegex(errors.getvalue(), "(union|payload|ubox)")

    def test_a_split_locals_tag_proves_the_payload_it_guards(self):
        # The tag half of a local that unionslots split is a tag though no ubox reads it, where
        # only tests of it against members' numbers do (UnionProof.tag_slots): the test then
        # proves the read of the payload that was stored with that tag on every path. Without
        # that rule the proof reports the read, as it did for an int | float local given an int
        # that isinstance() narrowed from another union.
        for case in (split_local(), split_conditional()):
            with self.subTest(case=case.fn.f.name):
                case.g.verify(case.fn, False)
                errors = StringIO()
                with patch.object(UnionProof, "tag_slots", lambda proof, fn: None), redirect_stderr(errors), self.assertRaises(SystemExit):
                    case.g.verify(case.fn, False)
                self.assertRegex(errors.getvalue(), r"block isfloat: slot\.unpack interprets payload %t\d+ as float without its tag proof")

    def test_a_split_locals_payload_still_needs_its_own_tag_test(self):
        # What the rule must not admit: a read without the test (no_test), under the test of the
        # other member (other_member), of a payload stored with another member's tag (wrong_tag,
        # crossed: the phis' values of different branches), or that no path stored (no_default).
        # And what is no tag slot, so that its tests prove nothing, as before: one tested against
        # a number that is no member's (no_member, which would take an int that is no tag for
        # one), one that holds an int that may be no tag (any_int) and one whose load something
        # other than a test reads (arithmetic).
        controls = [(split_local(mode), "is" + where, member) for mode, where, member in (
            ("no_test", "float", "float"), ("other_member", "int", "int"), ("wrong_tag", "float", "float"), ("no_default", "float", "float"),
            ("no_member", "float", "float"), ("any_int", "float", "float"), ("arithmetic", "float", "float"))]
        controls += [(split_conditional(mode), "isfloat", "float") for mode in ("crossed", "any_int")]
        for case, block, member in controls:
            with self.subTest(case=case.fn.f.name):
                errors = StringIO()
                with redirect_stderr(errors), self.assertRaises(SystemExit):
                    case.g.verify(case.fn, False)
                self.assertRegex(errors.getvalue(), "block " + block + r": slot\.unpack interprets payload %t\d+ as " + member + " without its tag proof")

    def test_a_compiled_split_local_needs_its_tag_test_and_its_default(self):
        # The compiler's own IR for joined() of tests/programs/inference/union_local_narrowed_join.py:
        # it verifies, and no longer once the branch on the test of the tag half goes to the
        # float's read alone, or the store of the default's payload is dropped.
        source = """
def joined(x: int | str) -> None:
    y: int | float = 0.5
    if isinstance(x, int):
        y = x
    print(y)


joined(3)
joined("s")
"""
        seen = []
        module = Gen.ir_module

        def tag_slot(fn):
            return next(slot_register(s) for s in fn.slots if s.s == "y.tag")

        def without_test(fn):
            tags = [tmp for b in fn.blocks for i in b.code if i.op == "mem.load" and i.a[0].v == tag_slot(fn) for tmp in ["%t" + str(i.r[0])]]
            for b in fn.blocks:
                last = b.code[-1]
                test = next((i for i in b.code if i.op == "num.cmp" and i.a[0].v in tags), None)
                if test is not None and last.op == "cbr" and last.a[0].v == "%t" + str(test.r[0]):
                    last.op = "br"
                    last.a = []
                    last.b = last.b[:1]
                    return True
            return False

        def without_default(fn):
            entry = fn.blocks[0]
            pay = next(slot_register(s) for s in fn.slots if s.s == "y.pay")
            stores = [i for i in entry.code if i.op == "mem.store" and i.a[0].v == pay]
            entry.code = [i for i in entry.code if i not in stores]
            return len(stores) == 1

        def capture(gen):
            for fn in gen.fns:
                if fn.f.name != "joined":
                    continue
                gen.verify(fn, False)
                for change in (without_test, without_default):
                    broken = deepcopy(fn)
                    self.assertTrue(change(broken))
                    errors = StringIO()
                    with redirect_stderr(errors), self.assertRaises(SystemExit):
                        gen.verify(broken, False)
                    seen.append(errors.getvalue())
            return module(gen)

        with patch.dict(os.environ, {"PYSTACHY_IRCHECK": "1", "PYSTACHY_OPT": ""}), patch.object(Gen, "ir_module", capture):
            Gen().program(Loader([]).program("union_local_narrowed_join.py", source))
        self.assertEqual(len(seen), 2)
        for text in seen:
            self.assertRegex(text, r"bad IR in @f\.joined, block L\d+: slot\.unpack interprets payload %t\d+ as float without its tag proof")

    def test_dropping_a_narrowing_guard_is_rejected(self):
        case = basic("dropped_guard", "good")
        case.g.verify(case.fn, False)
        branch = case.fn.blocks[0].code[-1]
        branch.op = "br"
        branch.a = []
        branch.b = ["hit"]
        errors = StringIO()
        with redirect_stderr(errors), self.assertRaises(SystemExit):
            case.g.verify(case.fn, False)
        self.assertIn("union.payload needs tag int", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
