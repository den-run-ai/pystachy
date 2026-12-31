"""Lists, dicts and sets whose arrays the collector does not scan: no pointer-typed use reaches one.

Each refutation corrupts actual compiler IR of examples/gc_arrays.py as a compiler bug could: an
empty list's type hole resolved to a numeric list where its items are strs (#603's shape), the
atomic allocator where items may be pointers, an int key kind for a dict of str keys, a set's key
hole resolved to ints, a function returning an atomic list as a list of strs, an atomic list stored
where memory holds a list of strs, one passed for a parameter that is a list of strs, dicts and
sets that only runtime functions hold made atomic where strs are written into them, an int key
kind for a set or dict.fromkeys keys a list's strs fill, a str stored by list.store into a list of
ints, atomic lists in globals that an open view stores (another view loads them as lists of strs)
or that every view leaves open (their loads assume what their stores hold), an atomic open
template result, a dict of str keys re-kinded to int keys by empty.kind, a generator of lists of
ints declared to yield lists of strs, a consumer unpacking them as lists of strs, and an atomic list
in a global that a disagreeing view or an escaped address leaves untyped. ItemTypeTests corrupt a
small program's IR: an atomic list, every view local to it a list of ints, packed as a list of strs,
as the item of a list of lists of strs or of a tuple, or passed through a Callable of lists of strs;
IndirectWordTests, one passed through a protocol method of lists of strs or returned by a generator
that yield from reads as a list of strs. Lean must reject each, while the original stays proved.
ContainerSubclassTests corrupt the header copies of a list and a dict subclass (a source of
numbers, a word of another container or none, a use before the copy, rejected or unsupported) and
the key kind of a dict of a class named K, which is a class and not a placeholder.
"""
import copy
import os
from pathlib import Path
import tempfile
import unittest

import check_lean_boundary as boundary
import check_lean_gc as gc
from test_lean_boundary import instruction
from test_lean_union_effects import inspect

ROOT = Path(__file__).resolve().parent.parent
CHECKER = boundary.DEFAULT_CHECKER


class VariablePositionTests(unittest.TestCase):
    """A runtime signature's type variable is open where the signature names it; a program's class
    of its name (class R, class U) is a class there and elsewhere."""

    def test_a_class_of_a_variables_name_holds_pointers(self):
        for name in ("R", "U"):
            with self.subTest(name=name):
                self.assertTrue(gc.holds_pointer(name))
                self.assertEqual(gc.arrays(f"list[{name}]"), [("", ["none", "scanned"])])

    def test_a_signatures_variable_is_open_at_its_position(self):
        operands = [{"value": "%t1", "type": "*R"}, {"value": "%t2", "type": "*R"}, {"value": "@d", "type": "#"}]
        eq = {"op": "rt", "text": "eq", "operands": operands}  # (eq: bool:*T,*U,#)
        self.assertEqual([gc.operand_view(eq, j) for j in range(2)], ["*?T", "*?U"])
        self.assertIsNone(gc.holds_pointer(gc.operand_view(eq, 1)))
        self.assertEqual(gc.operand_view({"op": "phi", "text": "", "operands": operands}, 1), "*R")

    def test_a_class_of_a_placeholders_name_is_a_class_but_not_in_a_signature(self):
        # (class T: a class wherever the IR types a value by it, but list.get's result, *T in its
        # signature, stays open, as does a signature's operand)
        self.addCleanup(gc.use_classes, {})
        gc.use_classes({})
        self.assertIsNone(gc.holds_pointer("T"))
        gc.use_classes({"classes": {"T": {}}})
        self.assertTrue(gc.holds_pointer("T"))
        self.assertEqual(gc.arrays("dict[int,T]"), [("", ["none", "scanned"]), ("#keys", None)])
        self.assertEqual(gc.own_type({"op": "rt", "text": "list.get", "type": "*T"}), "*?T")
        self.assertEqual(gc.own_type({"op": "mem.load", "text": "", "type": "T"}), "T")
        operands = [{"value": "%t1", "type": "*T"}, {"value": "%t2", "type": "*T"}, {"value": "@d", "type": "#"}]
        self.assertIsNone(gc.holds_pointer(gc.operand_view({"op": "rt", "text": "eq", "operands": operands}, 0)))


class ArrayKindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for array kind controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.snapshot = inspect(ROOT / "tools/lean_boundary/examples/gc_arrays.py", Path(cls.temp.name) / "arrays")

    def sample(self):
        return copy.deepcopy(self.snapshot)

    @staticmethod
    def function(snapshot, symbol):
        return next(fn for fn in snapshot["functions"] if fn["symbol"] == symbol)

    @staticmethod
    def maker(fn, name):
        return next(op for block in fn["blocks"] for op in block["operations"] if op["op"] == "rt" and op["text"] == name)

    def status(self, snapshot, symbol):
        report, _ = gc.check_all(snapshot, CHECKER)
        return next(r["status"] for r in report["records"] if r["function"] == symbol)

    def test_example_proves_every_use(self):
        report, code = gc.check_all(self.sample(), CHECKER)
        self.assertEqual(code, 0, [r for r in report["records"] if r["status"] != "accepted"])
        self.assertEqual(report["proved_obligations"], report["obligations"])
        self.assertGreaterEqual(report["obligations"], 20)

    def test_hole_resolved_to_numbers_for_strs_is_rejected(self):
        snapshot = self.sample()
        hole = self.maker(self.function(snapshot, "@f.labels"), "list.new")["immediate"]
        self.assertEqual(snapshot["holes"][hole], "list[str]")
        snapshot["holes"][hole] = "list[int]"
        self.assertEqual(self.status(snapshot, "@f.labels"), "rejected")

    def test_atomic_allocator_for_pointer_items_is_rejected(self):
        snapshot = self.sample()
        main = self.function(snapshot, "@main.init")
        self.maker(main, "list.new")["text"] = "list.new_atomic"
        self.assertEqual(self.status(snapshot, "@main.init"), "rejected")

    def test_int_key_kind_for_str_keys_is_rejected(self):
        snapshot = self.sample()
        made = self.maker(self.function(snapshot, "@f.counts"), "dict.new_atomic")
        self.assertEqual(made["operands"][0]["value"], "1")
        made["operands"][0]["value"] = "0"
        self.assertEqual(self.status(snapshot, "@f.counts"), "rejected")

    def test_set_key_hole_resolved_to_ints_for_tuples_is_rejected(self):
        snapshot = self.sample()
        hole = self.maker(self.function(snapshot, "@f.pairs"), "set.new")["immediate"]
        snapshot["holes"][hole] = "set[int]"
        self.assertEqual(self.status(snapshot, "@f.pairs"), "rejected")

    def test_atomic_result_declared_pointer_list_is_rejected(self):
        snapshot = self.sample()
        self.function(snapshot, "@f.numbers")["return_representation"] = "list[str]"
        self.assertEqual(self.status(snapshot, "@f.numbers"), "rejected")

    def test_atomic_list_stored_in_pointer_list_memory_is_rejected(self):
        snapshot = self.sample()
        main = self.function(snapshot, "@main.init")
        store = next(op for block in main["blocks"] for op in block["operations"]
                     if op["op"] == "mem.store" and op["operands"][0]["value"] == "@g.squares")
        store["operands"][0]["type"] = "&list[str]"
        self.assertEqual(self.status(snapshot, "@main.init"), "rejected")

    def test_atomic_argument_for_pointer_list_parameter_is_rejected(self):
        # (the caller's view agrees with what it passes; the callee's declared parameter does not)
        snapshot = self.sample()
        main = self.function(snapshot, "@main.init")
        call = next(op for block in main["blocks"] for op in block["operations"]
                    if op["op"] == "call" and op["text"] == "@f.counts")
        squares = next(op for block in main["blocks"] for op in block["operations"]
                       if op["op"] == "call" and op["text"] == "@f.numbers")
        call["operands"][0] = {"value": f"%t{squares['results'][0]}", "type": "list[int]"}
        self.assertEqual(self.status(snapshot, "@main.init"), "rejected")

    def test_runtime_held_dict_with_numeric_hole_is_rejected(self):
        # (only dict.set and len hold it: its item writes are checked, not a typed use)
        for resolved in ("dict[str,int]", "dict[int,str]"):
            snapshot = self.sample()
            hole = self.maker(self.function(snapshot, "@f.distinct"), "dict.new")["immediate"]
            self.assertEqual(snapshot["holes"][hole], "dict[str,str]")
            snapshot["holes"][hole] = resolved
            self.assertEqual(self.status(snapshot, "@f.distinct"), "rejected", resolved)

    def test_runtime_held_set_with_numeric_hole_is_rejected(self):
        snapshot = self.sample()
        made = next(op for block in self.function(snapshot, "@f.distinct")["blocks"] for op in block["operations"]
                    if op["op"] == "rt" and op["text"] == "set.new" and op["immediate"] > 0)
        self.assertEqual(snapshot["holes"][made["immediate"]], "set[str]")
        snapshot["holes"][made["immediate"]] = "set[int]"
        self.assertEqual(self.status(snapshot, "@f.distinct"), "rejected")

    def test_int_key_kind_for_set_of_listed_strs_is_rejected(self):
        # (set(words): set.update_list writes the list's strs, whatever the set's views say)
        snapshot = self.sample()
        made = next(op for block in self.function(snapshot, "@f.distinct")["blocks"] for op in block["operations"]
                    if op["op"] == "rt" and op["text"] == "set.new" and op["immediate"] == 0)
        self.assertEqual(made["operands"][0]["value"], "1")
        made["operands"][0]["value"] = "0"
        self.assertEqual(self.status(snapshot, "@f.distinct"), "rejected")

    def test_int_key_kind_for_keys_of_listed_strs_is_rejected(self):
        # (dict.fromkeys(words, 0): the new dict's keys are the list's strs)
        snapshot = self.sample()
        made = self.maker(self.function(snapshot, "@f.distinct"), "dict.fromkeys")
        self.assertEqual(made["operands"][0]["value"], "1")
        made["operands"][0]["value"] = "0"
        self.assertEqual(self.status(snapshot, "@f.distinct"), "rejected")

    @staticmethod
    def accesses(snapshot, address):
        return [op for fn in snapshot["functions"] for block in fn["blocks"] for op in block["operations"]
                if op["op"] in ("mem.load", "mem.store") and op["operands"][0]["value"] == address]

    def stored_list(self, snapshot, address):
        store = next(op for op in self.accesses(snapshot, address) if op["op"] == "mem.store")
        main = self.function(snapshot, "@main.init")
        return next(op for block in main["blocks"] for op in block["operations"]
                    if f"%t{op['results'][0] if op['results'] else -1}" == store["operands"][1]["value"])

    def test_atomic_list_stored_by_an_open_view_is_rejected(self):
        # (a store holds for every view of what it writes: queue's later load views it as list[str].
        # Gen.settle gives the new list and its store the type queue's hole got, so the open view the
        # frontend wrote, list[?], is opened again here; the settled store is rejected too)
        for opened in (False, True):
            with self.subTest(opened=opened):
                snapshot = self.sample()
                self.assertEqual({op["operands"][0]["type"] for op in self.accesses(snapshot, "@g.queue")}, {"&list[str]"})
                store = next(op for op in self.accesses(snapshot, "@g.queue") if op["op"] == "mem.store")
                made = self.stored_list(snapshot, "@g.queue")
                self.assertEqual((made["type"], snapshot["holes"][made["immediate"]]), ("list[str]", "list[str]"))
                if opened:
                    store["operands"] = [dict(store["operands"][0], type="&list[?]"), dict(store["operands"][1], type="list[?]")]
                    made["type"] = "list[?]"
                snapshot["holes"][made["immediate"]] = "list[int]"
                report, _ = gc.check_all(snapshot, CHECKER)
                record = next(r for r in report["records"] if r["function"] == "@main.init")
                self.assertEqual(record["status"], "rejected")
                self.assertIn("mem.store at", record["error"])
                self.assertIn(f"%t{made['results'][0]} in", record["error"])

    def test_atomic_open_result_is_rejected(self):
        # (fresh() returns list[?], which its caller types as a list of strs: open items are scanned)
        snapshot = self.sample()
        fresh = next(fn for fn in snapshot["functions"] if fn["symbol"].startswith("@f.fresh"))
        self.assertEqual(fresh["return_representation"], "list[?]")
        made = self.maker(fresh, "list.new")
        snapshot["holes"][made["immediate"]] = "list[int]"
        self.assertEqual(self.status(snapshot, fresh["symbol"]), "rejected")

    def test_dict_rekinded_to_int_keys_is_rejected(self):
        # (an empty.kind storing int keys' kind into the dict of str keys counts() fills: its next key
        # table is atomic, whatever table it has)
        snapshot = self.sample()
        counts = self.function(snapshot, "@f.counts")
        made = self.maker(counts, "dict.new_atomic")
        block = next(block for block in counts["blocks"] if made in block["operations"])
        fresh = max(n for block in counts["blocks"] for op in block["operations"] for n in op["results"]) + 1
        block["operations"].insert(block["operations"].index(made) + 1, {
            "op": "empty.kind", "text": "", "type": "", "immediate": 0, "descriptor": "", "results": [fresh],
            "targets": [], "operands": [{"value": f"%t{made['results'][0]}", "type": "dict[int,int]"}]})
        self.assertEqual(self.status(snapshot, "@f.counts"), "rejected")

    def test_open_global_holds_what_its_stores_hold(self):
        # (every view of spare made open, as the compiler leaves some globals: its loads assume what
        # its stores are checked to hold)
        snapshot = self.sample()
        for op in self.accesses(snapshot, "@g.spare"):
            op["operands"][0]["type"] = "&list[?]"
            if op["op"] == "mem.load":
                op["type"] = "list[?]"
        self.assertEqual(self.status(copy.deepcopy(snapshot), "@main.init"), "accepted")
        made = self.stored_list(snapshot, "@g.spare")
        snapshot["holes"][made["immediate"]] = "list[int]"
        self.assertEqual(self.status(snapshot, "@main.init"), "rejected")

    def test_str_item_stored_into_list_of_ints_is_rejected(self):
        # (out[i] = ... as list.store: a word the IR types as a str written into a list of ints,
        # whose array may be atomic: the item write is checked whatever the list's view says)
        snapshot = self.sample()
        bumped = self.function(snapshot, "@f.bumped")
        store = next(op for block in bumped["blocks"] for op in block["operations"] if op["op"] == "list.store")
        self.assertEqual([a["type"] for a in store["operands"]], ["list[int]", "int", "*int"])
        store["operands"][2]["type"] = "*str"
        self.assertEqual(self.status(snapshot, "@f.bumped"), "rejected")

    def test_generator_yielding_atomic_lists_as_strs_is_rejected(self):
        # (rows() yields copies of a list of ints, atomic: declared to yield lists of strs, its
        # consumers would keep strs in them. Each suspension is checked by the yield type)
        snapshot = self.sample()
        rows = next(fn for fn in snapshot["functions"] if fn["symbol"].startswith("@f.rows"))
        self.assertEqual(rows["return_representation"], "gen[list[int]]")
        self.assertTrue(any(op["op"] == "gen.yield" for block in rows["blocks"] for op in block["operations"]))
        self.assertEqual(self.status(copy.deepcopy(snapshot), rows["symbol"]), "accepted")
        rows["return_representation"] = "gen[list[str]]"
        self.assertEqual(self.status(snapshot, rows["symbol"]), "rejected")

    def test_consumer_unpacking_a_yield_as_strs_is_rejected(self):
        # (rows() stays gen[list[int]]; main.init's comprehension unpacks a row as list[str] and
        # appends a str to it. The unpack assumes no more than the generator's yield type allows)
        snapshot = self.sample()
        main = self.function(snapshot, "@main.init")
        block, offset, unpack = next((block, offset, op) for block in main["blocks"]
                                     for offset, op in enumerate(block["operations"])
                                     if op["op"] == "slot.unpack" and op["type"] == "list[int]")
        unpack["type"] = "list[str]"
        self.assertEqual(self.status(copy.deepcopy(snapshot), "@main.init"), "accepted")
        block["operations"][offset + 1:offset + 1] = [
            instruction("slot.pack", "*str", results=[9201], operands=[("@s.6", "str")]),
            instruction("rt", "None", "list.append", operands=[(f"%t{unpack['results'][0]}", "list[str]"), ("%t9201", "*str")])]
        self.assertEqual(self.status(snapshot, "@main.init"), "rejected")

    def test_atomic_list_in_an_untyped_global_is_rejected(self):
        # (the open-view corruption above, with one access more that leaves queue untyped: its store
        # viewing it as a set, a load viewing it as a dict, or its address compared. The loads of an
        # untyped word assume nothing, so enqueue's append of strs is rejected)
        def as_set(snapshot, store):
            store["operands"][0]["type"] = "&set[?]"

        def dict_load(snapshot, store):
            self.function(snapshot, "@f.enqueue")["blocks"][0]["operations"].insert(
                1, instruction("mem.load", "dict[?,?]", results=[9202], operands=[("@g.queue", "&dict[?,?]")]))

        def compared(snapshot, store):
            self.function(snapshot, "@f.enqueue")["blocks"][0]["operations"].insert(
                1, instruction("ptr.cmp", "bool", "==", results=[9203], operands=[("@g.queue", "%ptr"), ("null", "None")]))
        for access in (as_set, dict_load, compared):
            with self.subTest(access=access.__name__):
                snapshot = self.sample()
                store = next(op for op in self.accesses(snapshot, "@g.queue") if op["op"] == "mem.store")
                made = self.stored_list(snapshot, "@g.queue")
                store["operands"] = [dict(store["operands"][0], type="&list[?]"), dict(store["operands"][1], type="list[?]")]
                made["type"] = "list[?]"
                snapshot["holes"][made["immediate"]] = "list[int]"
                access(snapshot, store)
                report, _ = gc.check_all(snapshot, CHECKER)
                record = next(r for r in report["records"] if r["function"] == "@f.enqueue")
                self.assertEqual(record["status"], "rejected")
                self.assertIn("known: nothing", record["error"])

    def test_missing_holes_fail_closed(self):
        snapshot = self.sample()
        del snapshot["holes"]
        with self.assertRaisesRegex(ValueError, "type holes missing"):
            gc.check_all(snapshot, CHECKER)


NESTED = '''from typing import Callable


def build(n: int) -> list[list[str]]:
    rows: list[list[str]] = []
    for i in range(n):
        rows.append([])
    return rows


def fill(rows: list[list[str]]) -> None:
    for row in rows:
        row.append("x")


def apply(f: Callable[[list[str]], None], xs: list[str]) -> None:
    f(xs)


def shout(xs: list[str]) -> None:
    xs.append("!")


def pair(xs: list[str]) -> tuple[list[str], int]:
    return (xs, len(xs))


r = build(3)
fill(r)
words = ["a"]
apply(shout, words)
t = pair(["b"])
t[0].append("c")
print(r, words, t)
'''


class ItemTypeTests(unittest.TestCase):
    """A container that a word holds as a list's item, a tuple's or an indirect call's argument: its
    arrays are obliged at each type that describes them (the pack's own type, the receiver's or
    tuple's item type, the Callable's parameter type), whatever the views local to it say. Each
    corruption makes a list atomic, with every view of it there a list of ints, where readers of
    the word (fill, main.init, shout) append strs to it."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for item type controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        source = Path(cls.temp.name) / "nested.py"
        source.write_text(NESTED)
        cls.snapshot = inspect(source, Path(cls.temp.name) / "nested")

    def rejected(self, snapshot, symbol, site):
        # (rejected, at the obligation the corruption breaks: its first unproved one is at site)
        report, _ = gc.check_all(snapshot, CHECKER)
        record = next(r for r in report["records"] if r["function"] == symbol)
        self.assertEqual(record["status"], "rejected")
        self.assertTrue(record["error"].startswith(site), record["error"])

    @staticmethod
    def located(fn, predicate):
        return next((block, offset, op) for block in fn["blocks"] for offset, op in enumerate(block["operations"])
                    if predicate(op))

    def test_original_proves_every_use(self):
        report, code = gc.check_all(copy.deepcopy(self.snapshot), CHECKER)
        self.assertEqual(code, 0, [r for r in report["records"] if r["status"] != "accepted"])
        self.assertEqual(report["proved_obligations"], report["obligations"])

    def atomic_row(self, item_type):
        # (build's [] made atomic, packed as a list of ints; the packed word typed item_type)
        snapshot = copy.deepcopy(self.snapshot)
        build = ArrayKindTests.function(snapshot, "@f.build")
        _, _, made = self.located(build, lambda op: op["op"] == "rt" and op["text"] == "list.new" and op["type"] == "list[str]")
        _, _, pack = self.located(build, lambda op: op["op"] == "slot.pack")
        _, _, append = self.located(build, lambda op: op["op"] == "rt" and op["text"] == "list.append")
        self.assertEqual(pack["operands"][0]["value"], f"%t{made['results'][0]}")
        made["text"], made["type"] = "list.new_atomic", "list[int]"
        pack["operands"][0]["type"] = "list[int]"
        pack["type"] = append["operands"][1]["type"] = item_type
        return snapshot

    def test_atomic_list_packed_as_a_list_of_strs_is_rejected(self):
        # (the pack's own type, *list[str], is what fill's read of the item assumes)
        self.rejected(self.atomic_row("*list[str]"), "@f.build", "slot.pack at")

    def test_atomic_item_of_a_list_of_lists_of_strs_is_rejected(self):
        # (every view at the append says list[int]; only rows' item type, list[str], does not)
        self.rejected(self.atomic_row("*list[int]"), "@f.build", "rt at")

    def test_atomic_item_of_a_tuple_of_a_list_of_strs_is_rejected(self):
        # (pair packs an atomic list as its tuple[list[str],int] item, which main.init appends to;
        # the store's text too made list[int], so that only the tuple's type disagrees)
        for text in ("list[str]", "list[int]"):
            with self.subTest(text=text):
                snapshot = copy.deepcopy(self.snapshot)
                pair = ArrayKindTests.function(snapshot, "@f.pair")
                block, offset, pack = self.located(pair, lambda op: op["op"] == "slot.pack")
                word = f"%t{pack['results'][0]}"
                _, _, store = self.located(pair, lambda op, word=word: op["op"] == "tuple.store"
                                           and op["operands"][1]["value"] == word)
                block["operations"].insert(offset, instruction("rt", "list[int]", "list.new_atomic", results=[9301],
                                                               operands=[("0", "int")]))
                pack["operands"][0] = {"value": "%t9301", "type": "list[int]"}
                pack["type"] = store["operands"][1]["type"] = "*list[int]"
                store["text"] = text
                self.rejected(snapshot, "@f.pair", "tuple.store at")

    def test_atomic_argument_of_a_callable_of_strs_is_rejected(self):
        # (apply's f(xs) passes an atomic list, viewed as list[int], to a Callable[[list[str]], None]:
        # shout appends to it. A direct call is checked at shout's parameter type; this at the
        # Callable's)
        snapshot = copy.deepcopy(self.snapshot)
        apply = ArrayKindTests.function(snapshot, "@f.apply")
        block, offset, icall = self.located(apply, lambda op: op["op"] == "icall")
        self.assertEqual(icall["operands"][2]["type"], "list[str]")
        block["operations"].insert(offset, instruction("rt", "list[int]", "list.new_atomic", results=[9302],
                                                       operands=[("0", "int")]))
        icall["operands"][2] = {"value": "%t9302", "type": "list[int]"}
        self.rejected(snapshot, "@f.apply", "icall at")


DISPATCH = '''from typing import Protocol


class Sink(Protocol):
    def take(self, xs: list[str], /) -> int: ...


class Box:
    def take(self, xs: list[str], /) -> int:
        xs.append("!")
        return len(xs)


def feed(s: Sink, xs: list[str]) -> int:
    return s.take(xs)


def rows():
    yield 1
    return ["r"]


def outer():
    got = yield from rows()
    got.append("s")
    yield len(got)


print(feed(Box(), ["a"]), list(outer()))
'''


class IndirectWordTests(unittest.TestCase):
    """Types the IR gives an icall's callee or a generator's returned word other than by the use's
    view: an interface method's icall reaches the code at its slot of each interface table made for
    the protocol (Box.take's adapter, which appends strs), and yield from reads the word that the
    generator a direct call made returned (rows' gen.ret, packed as a list of strs). Each corruption
    passes or returns an atomic list, every view of it there a list of ints."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for indirect word controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        source = Path(cls.temp.name) / "dispatch.py"
        source.write_text(DISPATCH)
        cls.snapshot = inspect(source, Path(cls.temp.name) / "dispatch")

    def record(self, snapshot, symbol):
        report, _ = gc.check_all(snapshot, CHECKER)
        return next(r for r in report["records"] if r["function"] == symbol)

    def test_original_proves_every_use(self):
        report, code = gc.check_all(copy.deepcopy(self.snapshot), CHECKER)
        self.assertEqual(code, 0, [r for r in report["records"] if r["status"] != "accepted"])
        self.assertEqual(report["proved_obligations"], report["obligations"])

    def test_atomic_list_through_a_protocol_method_of_strs_is_rejected(self):
        # (Sink.take dispatches through the protocol's table to Box.take's adapter, of list[str])
        snapshot = copy.deepcopy(self.snapshot)
        take = ArrayKindTests.function(snapshot, "@m.Sink.take")
        block, offset, icall = ItemTypeTests.located(take, lambda op: op["op"] == "icall")
        self.assertEqual(icall["operands"][2]["type"], "list[str]")
        block["operations"].insert(offset, instruction("rt", "list[int]", "list.new_atomic", results=[9401],
                                                       operands=[("0", "int")]))
        icall["operands"][2] = {"value": "%t9401", "type": "list[int]"}
        record = self.record(snapshot, "@m.Sink.take")
        self.assertEqual(record["status"], "rejected")
        self.assertTrue(record["error"].startswith("icall at"), record["error"])

    def test_atomic_list_returned_to_yield_from_as_strs_is_rejected(self):
        # (rows returns an atomic list, packed as a list of ints; outer unpacks it as a list of
        # strs, keeps it in got, a list of strs, and appends to it)
        snapshot = copy.deepcopy(self.snapshot)
        rows = next(fn for fn in snapshot["functions"] if fn["symbol"].startswith("@f.rows"))
        block, offset, ret = ItemTypeTests.located(rows, lambda op: op["op"] == "gen.ret" and op["operands"])
        block["operations"][offset:offset] = [
            instruction("rt", "list[int]", "list.new_atomic", results=[9402], operands=[("0", "int")]),
            instruction("slot.pack", "*list[int]", results=[9403], operands=[("%t9402", "list[int]")])]
        ret["operands"][0] = {"value": "%t9403", "type": "%slot"}
        outer = next(fn for fn in snapshot["functions"] if fn["symbol"].startswith("@f.outer"))
        report, _ = gc.check_all(snapshot, CHECKER)
        records = {r["function"]: r for r in report["records"]}
        self.assertEqual(records[outer["symbol"]]["status"], "rejected")
        self.assertTrue(records[outer["symbol"]]["error"].startswith("mem.store at"), records[outer["symbol"]]["error"])
        self.assertEqual(records[rows["symbol"]]["status"], "accepted")


class BoxPayloadTests(unittest.TestCase):
    """A list or dict that becomes an Any value by reference (dyn.ref) is a box's payload, whose
    arrays the runtime writes boxes into, in the functions of
    tests/programs/inference/dynany_box_gc_payloads.py. The box is a use of the container at its own
    type and at its DynType's payload type (BOXES), whatever the signature's %ptr says: a list made
    atomic, as a compiler bug could make it, and an int list given the box of a list of Any values
    are rejected, where a function whose containers only become boxes was not checked at all."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for box payload controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.snapshot = inspect(ROOT / "tests/programs/inference/dynany_box_gc_payloads.py", Path(cls.temp.name) / "boxes")

    def record(self, snapshot, symbol):
        report, _ = gc.check_all(snapshot, CHECKER)
        return next(r for r in report["records"] if r["function"] == symbol)

    def test_original_proves_every_box(self):
        report, code = gc.check_all(copy.deepcopy(self.snapshot), CHECKER)
        self.assertEqual(code, 0, [r for r in report["records"] if r["status"] != "accepted"])
        self.assertEqual(report["proved_obligations"], report["obligations"])
        self.assertEqual(self.record(copy.deepcopy(self.snapshot), "@f.made")["status"], "accepted")

    def test_atomic_payloads_are_rejected(self):
        # (made's list and mapped's dict become boxes alone; held's list is also in a typed variable)
        for symbol, maker, atomic in (("@f.made", "list.new", "list.new_atomic"), ("@f.held", "list.new", "list.new_atomic"),
                                      ("@f.mapped", "dict.new", "dict.new_atomic")):
            with self.subTest(symbol=symbol):
                snapshot = copy.deepcopy(self.snapshot)
                ArrayKindTests.maker(ArrayKindTests.function(snapshot, symbol), maker)["text"] = atomic
                self.assertEqual(self.record(snapshot, symbol)["status"], "rejected")

    def test_int_list_in_a_box_of_any_values_is_rejected(self):
        snapshot = copy.deepcopy(self.snapshot)
        boxed = ArrayKindTests.maker(ArrayKindTests.function(snapshot, "@f.ints"), "dyn.ref")
        self.assertEqual(boxed["operands"][0]["value"], "@pys_dyntype_intlist")
        boxed["operands"][0]["value"] = "@pys_dyntype_list"
        self.assertEqual(self.record(snapshot, "@f.ints")["status"], "rejected")


class SetOfAnyWriteTests(unittest.TestCase):
    """A set of Any values' methods of another Any value write that value's elements, boxes, into
    the set's table or a new set's (WRITES and FILLS: set.update_dyn, set.ixor_dyn,
    set.union_more_dyn, set.and_dyn, set.xor_dyn, set.frozen_dyn), in the functions of
    tests/programs/inference/dynany_set_gc_writes.py. Each write is an obligation of its own: the
    same call of a function that writes none of those words (set.isub_dyn, set.sub_dyn) has fewer.
    A frozenset made with the atomic key kind, as a compiler bug could, is rejected, while the
    original stays proved."""

    # (each writer's function, and the runtime function of its signature that writes none)
    WRITERS = {"@f.merged": ("set.update_dyn", "set.isub_dyn"), "@f.toggled": ("set.ixor_dyn", "set.isub_dyn"),
               "@f.common": ("set.and_dyn", "set.sub_dyn"), "@f.flipped": ("set.xor_dyn", "set.sub_dyn")}

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for set write controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.snapshot = inspect(ROOT / "tests/programs/inference/dynany_set_gc_writes.py", Path(cls.temp.name) / "sets")

    def record(self, snapshot, symbol):
        report, _ = gc.check_all(snapshot, CHECKER)
        return next(r for r in report["records"] if r["function"] == symbol)

    def test_original_proves_every_write(self):
        report, code = gc.check_all(copy.deepcopy(self.snapshot), CHECKER)
        self.assertEqual(code, 0, [r for r in report["records"] if r["status"] != "accepted"])
        self.assertEqual(report["proved_obligations"], report["obligations"])

    def test_each_write_of_boxes_is_an_obligation(self):
        for symbol, (writer, other) in self.WRITERS.items():
            with self.subTest(symbol=symbol):
                original = self.record(copy.deepcopy(self.snapshot), symbol)
                snapshot = copy.deepcopy(self.snapshot)
                ArrayKindTests.maker(ArrayKindTests.function(snapshot, symbol), writer)["text"] = other
                self.assertLess(self.record(snapshot, symbol)["obligations"], original["obligations"])

    def test_union_of_boxes_into_a_copy_is_an_obligation(self):
        # (s.union(x, y): set.union_more_dyn writes x's and y's boxes into s's copy)
        original = self.record(copy.deepcopy(self.snapshot), "@f.joined")
        snapshot = copy.deepcopy(self.snapshot)
        fn = ArrayKindTests.function(snapshot, "@f.joined")
        for block in fn["blocks"]:
            block["operations"] = [op for op in block["operations"] if not (op["op"] == "rt" and op["text"] == "set.union_more_dyn")]
        self.assertEqual(self.record(snapshot, "@f.joined")["obligations"], original["obligations"] - 2)

    def test_atomic_frozenset_of_boxes_is_rejected(self):
        snapshot = copy.deepcopy(self.snapshot)
        made = ArrayKindTests.maker(ArrayKindTests.function(snapshot, "@f.frozen"), "set.frozen_dyn")
        self.assertTrue(made["operands"][1]["value"].startswith("ptrtoint (ptr @s."))
        made["operands"][1]["value"] = "0"
        self.assertEqual(self.record(snapshot, "@f.frozen")["status"], "rejected")


SUBCLASSES = '''class Words(list[str]):
    def add(self, word: str) -> "Words":
        self.append(word)
        return self


class Counts(dict[str, int]):
    def bump(self, key: str) -> None:
        self[key] = self.get(key, 0) + 1


class K:
    def __init__(self, n: int) -> None:
        self.n = n


def keyed(table: dict[K, int], k: K) -> int:
    table[k] = len(table)
    return table[k]


w = Words().add("a").add("b")
c = Counts()
c.bump("x")
print(w, c, keyed({}, K(1)))
'''


class ContainerSubclassTests(unittest.TestCase):
    """A list or dict subclass object is a container of its builtin view (Words is a list[str]):
    lowering makes it with alloc.fixed and copies into its hidden header words the header of a
    container of that view, whose arrays it has once every word is copied (header_copies); and a
    program class named as a type placeholder (K) is a class, so that keyed's table holds pointer
    keys. Corruptions: a header copied from an atomic list, a dict's header of int keys, a header
    word from another container, a header word not copied, a use before the copy, and an int key
    kind for the dict of K keys."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for container subclass controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        source = Path(cls.temp.name) / "subclasses.py"
        source.write_text(SUBCLASSES)
        cls.snapshot = inspect(source, Path(cls.temp.name) / "subclasses")

    def record(self, snapshot, symbol):
        report, _ = gc.check_all(snapshot, CHECKER)
        return next(r for r in report["records"] if r["function"] == symbol)

    @staticmethod
    def made(snapshot, cls):
        """main.init's block making a cls object, its alloc.fixed's offset and the header's source."""
        main = ArrayKindTests.function(snapshot, "@main.init")
        block, offset, alloc = ItemTypeTests.located(main, lambda op: op["op"] == "alloc.fixed" and op["type"] == cls)
        source = block["operations"][offset + 1]
        assert source["op"] == "rt" and source["text"] in ("list.new", "dict.new_atomic"), source
        return block, offset, source

    def test_original_proves_every_use(self):
        report, code = gc.check_all(copy.deepcopy(self.snapshot), CHECKER)
        self.assertEqual(code, 0, [r for r in report["records"] if r["status"] != "accepted"])
        self.assertEqual(report["proved_obligations"], report["obligations"])
        records = {r["function"]: r for r in report["records"]}
        for symbol in ("@main.init", "@m.Words.add", "@m.Counts.bump", "@f.keyed"):
            self.assertGreater(records[symbol]["obligations"], 0, symbol)

    def test_header_copied_from_an_atomic_list_is_rejected(self):
        # (Words.add appends a str to the object, a list of ints' copy)
        snapshot = copy.deepcopy(self.snapshot)
        _, _, source = self.made(snapshot, "Words")
        source["text"], source["type"] = "list.new_atomic", "list[int]"
        record = self.record(snapshot, "@main.init")
        self.assertEqual(record["status"], "rejected")
        self.assertTrue(record["error"].startswith("call at"), record["error"])

    def test_dict_header_of_int_keys_is_rejected(self):
        snapshot = copy.deepcopy(self.snapshot)
        _, _, source = self.made(snapshot, "Counts")
        self.assertEqual(source["operands"][0]["value"], "1")
        source["operands"][0]["value"] = "0"
        self.assertEqual(self.record(snapshot, "@main.init")["status"], "rejected")

    def test_header_word_of_another_container_is_unsupported(self):
        # (word 2, the items, from a second list: the object's header is no one container's)
        snapshot = copy.deepcopy(self.snapshot)
        block, offset, source = self.made(snapshot, "Words")
        block["operations"].insert(offset + 1, instruction("rt", "list[str]", "list.new", results=[9501],
                                                           operands=[("0", "int")]))
        address = next(op for op in block["operations"] if op["op"] == "mach.addr" and op["text"] == "list.header"
                       and op["operands"][1]["value"] == "2")
        address["operands"][0]["value"] = "%t9501"
        record = self.record(snapshot, "@main.init")
        self.assertEqual(record["status"], "unsupported")
        self.assertIn("not copied from one container", record["error"])

    def test_header_word_not_copied_is_unsupported(self):
        snapshot = copy.deepcopy(self.snapshot)
        block, offset, source = self.made(snapshot, "Words")
        word = next(op for op in block["operations"] if op["op"] == "mach.addr" and op["text"] == "list.header"
                    and op["operands"][1]["value"] == "3")
        load = next(op for op in block["operations"] if op["op"] == "mach.load"
                    and op["operands"][0]["value"] == f"%t{word['results'][0]}")
        block["operations"] = [op for op in block["operations"] if not (
            op["op"] == "mem.store" and op["operands"][1]["value"] == f"%t{load['results'][0]}")]
        record = self.record(snapshot, "@main.init")
        self.assertEqual(record["status"], "unsupported")
        self.assertIn("not copied from one container", record["error"])

    def test_use_before_the_header_copy_is_rejected(self):
        # (Words.add given the new object before its header is copied: it has no arrays yet)
        snapshot = copy.deepcopy(self.snapshot)
        block, offset, _ = self.made(snapshot, "Words")
        add = next(op for op in block["operations"] if op["op"] == "call" and op["text"] == "@m.Words.add")
        block["operations"].insert(offset + 1, dict(copy.deepcopy(add), results=[9502]))
        record = self.record(snapshot, "@main.init")
        self.assertEqual(record["status"], "rejected")
        self.assertTrue(record["error"].startswith(f"call at {block['label']}:{offset + 1}"), record["error"])

    def test_int_key_kind_for_a_dict_of_class_k_keys_is_rejected(self):
        # (K is the program's class, not a placeholder: keyed's table holds pointer keys)
        snapshot = copy.deepcopy(self.snapshot)
        main = ArrayKindTests.function(snapshot, "@main.init")
        _, _, made = ItemTypeTests.located(main, lambda op: op["op"] == "rt" and op["type"] == "dict[K,int]")
        self.assertTrue(made["operands"][0]["value"].startswith("ptrtoint (ptr @s."))
        made["operands"][0]["value"] = "0"
        record = self.record(snapshot, "@main.init")
        self.assertEqual(record["status"], "rejected")
        self.assertTrue(record["error"].startswith("call at"), record["error"])


# (a set and a frozenset subclass: Tags.mark adds a str to the object, Frozen is made of a list)
SET_SUBCLASSES = '''class Tags(set[str]):
    def mark(self, t: str) -> None:
        self.add(t)


class Frozen(frozenset[str]):
    def has(self, t: str) -> bool:
        return t in self


t = Tags()
t.mark("a")
t.add("b")
f = Frozen(["x", "y"])
print(sorted(t), f.has("x"), f.has("z"), len(f))
'''


class SetSubclassTests(unittest.TestCase):
    """A set or frozenset subclass object is a container of its builtin view (Tags is a set[str],
    Frozen a frozenset[str]), as a list or dict subclass is: lowering copies into its header words
    (" set.k", " frozenset.k") the header of a new set, through set.header or frozenset.header.
    Corruptions: a header copied from a set of int keys, a header word from another container, a
    header word not copied, a frozenset's header read as a set's, and a use before the copy."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for set subclass controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        source = Path(cls.temp.name) / "set_subclasses.py"
        source.write_text(SET_SUBCLASSES)
        cls.snapshot = inspect(source, Path(cls.temp.name) / "set_subclasses")

    def record(self, snapshot, symbol):
        report, _ = gc.check_all(snapshot, CHECKER)
        return next(r for r in report["records"] if r["function"] == symbol)

    @staticmethod
    def made(snapshot, cls):
        """main.init's block making a cls object, its alloc.fixed's offset and the header's source."""
        main = ArrayKindTests.function(snapshot, "@main.init")
        block, offset, alloc = ItemTypeTests.located(main, lambda op: op["op"] == "alloc.fixed" and op["type"] == cls)
        source = block["operations"][offset + 1]
        assert source["op"] == "rt" and source["text"] == "set.new", source
        return block, offset, source

    @staticmethod
    def header_word(block, text, word):
        return next(op for op in block["operations"] if op["op"] == "mach.addr" and op["text"] == text
                    and op["operands"][1]["value"] == str(word))

    def test_original_proves_every_use(self):
        report, code = gc.check_all(copy.deepcopy(self.snapshot), CHECKER)
        self.assertEqual(code, 0, [r for r in report["records"] if r["status"] != "accepted"])
        records = {r["function"]: r for r in report["records"]}
        for symbol in ("@main.init", "@m.Tags.mark"):
            self.assertGreater(records[symbol]["obligations"], 0, symbol)

    def test_header_copied_from_a_set_of_int_keys_is_rejected(self):
        # (Tags.mark adds a str to the object, an atomic set's copy)
        snapshot = copy.deepcopy(self.snapshot)
        _, _, source = self.made(snapshot, "Tags")
        self.assertEqual(source["operands"][0]["value"], "1")
        source["operands"][0]["value"] = "0"
        self.assertEqual(self.record(snapshot, "@main.init")["status"], "rejected")

    def test_header_word_of_another_container_is_unsupported(self):
        for cls, text in (("Tags", "set.header"), ("Frozen", "frozenset.header")):
            with self.subTest(cls=cls):
                snapshot = copy.deepcopy(self.snapshot)
                block, offset, source = self.made(snapshot, cls)
                block["operations"].insert(offset + 1, instruction("rt", "set[str]", "set.new", results=[9601],
                                                                   operands=[("1", "int")]))
                self.header_word(block, text, 5)["operands"][0]["value"] = "%t9601"
                record = self.record(snapshot, "@main.init")
                self.assertEqual(record["status"], "unsupported")
                self.assertIn("not copied from one container", record["error"])

    def test_header_word_not_copied_is_unsupported(self):
        snapshot = copy.deepcopy(self.snapshot)
        block, _, _ = self.made(snapshot, "Tags")
        word = self.header_word(block, "set.header", 6)
        load = next(op for op in block["operations"] if op["op"] == "mach.load"
                    and op["operands"][0]["value"] == f"%t{word['results'][0]}")
        block["operations"] = [op for op in block["operations"] if not (
            op["op"] == "mem.store" and op["operands"][1]["value"] == f"%t{load['results'][0]}")]
        record = self.record(snapshot, "@main.init")
        self.assertEqual(record["status"], "unsupported")
        self.assertIn("not copied from one container", record["error"])

    def test_a_later_header_store_through_an_optional_holder_is_unsupported(self):
        # (main.init stores, before Tags.mark adds a str, an atomic set's header word into t's,
        # through a holder of type Tags or opt[Tags]: an optional holder's field is its object's)
        for holder in ("Tags", "opt[Tags]"):
            with self.subTest(holder=holder):
                snapshot = copy.deepcopy(self.snapshot)
                block, _, _ = self.made(snapshot, "Tags")
                field = block["operations"][block["operations"].index(self.header_word(block, "set.header", 5)) + 1]
                self.assertEqual(field["op"], "field.addr")
                main = ArrayKindTests.function(snapshot, "@main.init")
                at, offset, mark = ItemTypeTests.located(main, lambda op: op["op"] == "call" and op["text"] == "@m.Tags.mark")
                at["operations"][offset:offset] = [
                    instruction("rt", "set[int]", "set.new", results=[9601], operands=[("0", "int")]),
                    instruction("mach.addr", "%ptr", "set.header", results=[9602], operands=[("%t9601", "%ptr"), ("5", "int")]),
                    dict(copy.deepcopy(field), results=[9603], operands=[{"value": mark["operands"][0]["value"], "type": holder}]),
                    instruction("mach.load", "str", results=[9604], operands=[("%t9602", "%ptr")]),
                    instruction("mem.store", "", operands=[("%t9603", "&str"), ("%t9604", "str")])]
                record = self.record(snapshot, "@main.init")
                self.assertEqual(record["status"], "unsupported")
                self.assertIn("not copied from one container", record["error"])

    def test_frozenset_header_read_as_a_sets_is_unsupported(self):
        snapshot = copy.deepcopy(self.snapshot)
        block, _, _ = self.made(snapshot, "Frozen")
        self.header_word(block, "frozenset.header", 3)["text"] = "set.header"
        record = self.record(snapshot, "@main.init")
        self.assertEqual(record["status"], "unsupported")
        self.assertIn("not copied from one container", record["error"])

    def test_use_before_the_header_copy_is_rejected(self):
        # (Tags.mark given the new object before its header is copied: it has no tables yet)
        snapshot = copy.deepcopy(self.snapshot)
        block, offset, _ = self.made(snapshot, "Tags")
        mark = next(op for b in ArrayKindTests.function(snapshot, "@main.init")["blocks"]
                    for op in b["operations"] if op["op"] == "call" and op["text"] == "@m.Tags.mark")
        call = dict(copy.deepcopy(mark), results=[])
        call["operands"][0]["value"] = f"%t{block['operations'][offset]['results'][0]}"
        block["operations"].insert(offset + 1, call)
        self.assertEqual(self.record(snapshot, "@main.init")["status"], "rejected")


class CoroutineResultTests(unittest.TestCase):
    """_pystachy_coro's peek() reads the word a finished coroutine's frame keeps its result in
    (GENRET), through a handle of static type coro[None,None,list[str]], as a list[str]
    (tests/programs/generators/coro_peek.py). That word holds what the coroutine's gen.ret packed,
    or null, where each generator function packs only the R its handle type declares and every
    other store into a frame's GENRET word stores null (declared_results). Corruptions: the
    coroutine's gen.ret packing another type than its declared R, and another store of a word into
    a frame's GENRET word."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for coroutine result controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.snapshot = inspect(Path(__file__).resolve().parent.parent / "tests/programs/generators/coro_peek.py",
                               Path(cls.temp.name) / "coro_peek")

    def peeks(self, snapshot):
        report, _ = gc.check_all(snapshot, CHECKER)
        found = {r["function"]: r["status"] for r in report["records"] if r["function"].startswith("@f._pystachy_coro$peek")}
        self.assertTrue(found)
        return set(found.values())

    def test_original_proves_each_read(self):
        self.assertTrue(gc.program_tables(copy.deepcopy(self.snapshot))["declared_results"])
        self.assertEqual(self.peeks(copy.deepcopy(self.snapshot)), {"accepted"})

    def test_a_gen_ret_of_another_type_than_its_declared_result_is_rejected(self):
        snapshot = copy.deepcopy(self.snapshot)
        words = ArrayKindTests.function(snapshot, "@f.words")
        producers = {f"%t{n}": op for block in words["blocks"] for op in block["operations"] for n in op["results"]}
        returned = next(op for block in words["blocks"] for op in block["operations"]
                        if op["op"] == "gen.ret" and op["operands"])
        pack = producers[returned["operands"][0]["value"]]
        self.assertEqual(pack["type"], "*list[str]")
        pack["type"] = "*list[int]"  # (an atomic list's word kept as a list of strs)
        self.assertFalse(gc.program_tables(copy.deepcopy(snapshot))["declared_results"])
        self.assertIn("rejected", self.peeks(snapshot))

    def test_another_store_into_a_frames_result_word_is_rejected(self):
        # (peek stores its handle's word into the frame's result word: no gen.ret made it)
        snapshot = copy.deepcopy(self.snapshot)
        peek = next(fn for fn in snapshot["functions"] if fn["symbol"].startswith("@f._pystachy_coro$peek"))
        for block in peek["blocks"]:
            for offset, op in enumerate(block["operations"]):
                if op["op"] == "mach.addr" and op["operands"][1]["value"] == "1":
                    block["operations"].insert(offset + 1, instruction(
                        "mach.store", "", operands=[(f"%t{op['results'][0]}", "%ptr"), (op["operands"][0]["value"], "%ptr")]))
                    break
            else:
                continue
            break
        self.assertFalse(gc.program_tables(copy.deepcopy(snapshot))["declared_results"])
        self.assertIn("rejected", self.peeks(snapshot))

    def test_a_raw_load_of_a_frames_result_word_takes_no_type(self):
        # (peek's read is a gen.value, which read_snapshot makes the load it stands for and lists
        # in gen_value_reads; the same load not listed, as an async generator's consumer loads an
        # item from that word, is given no type by the handle's R)
        snapshot = copy.deepcopy(self.snapshot)
        peeks = [fn for fn in snapshot["functions"]
                 if fn["symbol"].startswith("@f._pystachy_coro$peek") and fn.get(boundary.GEN_VALUE)]
        self.assertTrue(peeks)
        for fn in peeks:
            fn[boundary.GEN_VALUE] = []
        self.assertTrue(gc.program_tables(copy.deepcopy(snapshot))["declared_results"])
        report, _ = gc.check_all(snapshot, CHECKER)
        statuses = {r["function"]: r["status"] for r in report["records"]}
        self.assertEqual({statuses[fn["symbol"]] for fn in peeks}, {"rejected"})

    def test_a_store_into_a_frames_result_word_through_another_address_is_rejected(self):
        # (the same store, through an address that is mach.addr(promise, 1) only by what the
        # adapter would have to work out: a select of the promise, an address of its word 0, the
        # promise kept in a slot, or given to a call; each makes declared_results false)
        for case in ("select", "address of an address", "kept in a slot", "given to a call"):
            with self.subTest(case=case):
                snapshot = copy.deepcopy(self.snapshot)
                peek = next(fn for fn in snapshot["functions"] if fn["symbol"].startswith("@f._pystachy_coro$peek"))
                block, offset, op = next((block, offset, op) for block in peek["blocks"]
                                         for offset, op in enumerate(block["operations"])
                                         if op["op"] == "mach.addr" and op["operands"][1]["value"] == "1")
                promise = op["operands"][0]["value"]
                word = [instruction("mach.addr", "%ptr", "int", results=[9002], operands=[("%t9001", "%ptr"), ("1", "int")]),
                        instruction("mach.store", "", operands=[("%t9002", "%ptr"), (promise, "%ptr")])]
                if case == "select":
                    made = [instruction("select", "%ptr", results=[9001],
                                        operands=[("true", "bool"), (promise, "%ptr"), (promise, "%ptr")])] + word
                elif case == "address of an address":
                    made = [instruction("mach.addr", "%ptr", "int", results=[9001], operands=[(promise, "%ptr"), ("0", "int")])] + word
                elif case == "kept in a slot":
                    peek["slots"].append(instruction("slot", "%ptr", results=[9010]))
                    made = [instruction("mem.store", "", operands=[("%h.9010", "&%ptr"), (promise, "%ptr")]),
                            instruction("mem.load", "%ptr", results=[9001], operands=[("%h.9010", "&%ptr")])] + word
                else:
                    made = [instruction("call", "None", "@f.nothing", results=[9001], operands=[(promise, "%ptr")])]
                block["operations"][offset + 1:offset + 1] = made
                self.assertFalse(gc.program_tables(copy.deepcopy(snapshot))["declared_results"])
                self.assertIn("rejected", self.peeks(snapshot))


if __name__ == "__main__":
    unittest.main()
