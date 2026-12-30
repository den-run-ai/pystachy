"""The differential harness between the compiler's typed-IR verifier and the Lean checks.

Run with python3 -m unittest discover -s tools -p test_lean_ircheck_diff.py.
"""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

import check_lean_boundary as boundary
import lean_ircheck_diff as diff
import test_lean_generators as generators
from test_lean_union_effects import inspect

ROOT = Path(__file__).resolve().parent.parent
CHECKER = boundary.DEFAULT_CHECKER
if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1" and not CHECKER.is_file():
    raise RuntimeError("Lean checker is required; build tools/lean_boundary first")


class ClassificationTests(unittest.TestCase):
    """How two sides' verdicts make disagreements; needs no Lean build."""

    def test_findings_are_classified_by_their_text(self):
        self.assertIsNone(diff.category(None))
        self.assertEqual(diff.category("union.payload needs tag int for %t9"), "union")
        self.assertEqual(diff.category("dyn.payload of %t3 needs a guard"), "payload")
        self.assertEqual(diff.category("a phi after other ops"), "other")

    def test_each_kind_of_disagreement(self):
        verifier = {"@agree": None, "@lean": None, "@verifier": "union.payload needs tag int for %t9",
                    "@both": "union.payload needs tag int for %t9", "@own": None}
        lean = {check: {} for check in diff.OVERLAP + diff.LEAN_ONLY}
        lean["shape"] = {symbol: ("accepted", "") for symbol in verifier}
        lean["union"] = {"@agree": ("accepted", ""), "@lean": ("rejected", "needs a member"),
                         "@verifier": ("accepted", ""), "@both": ("rejected", "needs a member")}
        lean["fields"] = {"@own": ("rejected", "unset")}
        found = {(kind, symbol) for kind, symbol, _, _ in diff.disagreements(verifier, lean)}
        self.assertEqual(found, {("lean-rejects", "@lean"), ("verifier-rejects", "@verifier"), ("lean-only", "@own")})

    def test_an_unsupported_lean_verdict_is_a_disagreement(self):
        lean = {check: {} for check in diff.OVERLAP + diff.LEAN_ONLY}
        lean["payload"] = {"@f": ("unsupported", "a generator")}
        self.assertEqual([d[0] for d in diff.disagreements({"@f": None}, lean)], ["lean-rejects"])


@unittest.skipUnless(CHECKER.is_file(), "build tools/lean_boundary to run the Lean checks")
class HarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name) / "guards"
        cls.snapshot = inspect(ROOT / "tools/lean_boundary/examples/union_guards.py", directory)
        cls.raw = json.loads((directory / "typed-after.json").read_text())

    def scalar_branch(self, snapshot):
        """The first block of @f.scalar that ends in a two-way branch."""
        fn = next(f for f in snapshot["functions"] if f["symbol"] == "@f.scalar")
        return next(block for block in fn["blocks"] if block["operations"][-1]["op"] == "cbr")

    def test_both_sides_accept_the_example(self):
        verifier = diff.verifier_verdicts(self.raw)
        self.assertEqual(set(verifier.values()), {None})
        lean = diff.lean_verdicts(copy.deepcopy(self.snapshot), CHECKER, diff.access.DEFAULT_CHECKER)
        self.assertEqual(diff.disagreements(verifier, lean), [])
        self.assertEqual(lean["union"]["@f.scalar"][0], "accepted")

    def test_both_sides_reject_a_swapped_tag_test(self):
        raw, snapshot = copy.deepcopy(self.raw), copy.deepcopy(self.snapshot)
        for record in (raw, snapshot):
            branch = self.scalar_branch(record)["operations"][-1]
            branch["targets"] = branch["targets"][::-1]
        verifier = diff.verifier_verdicts(raw)
        self.assertEqual(diff.category(verifier["@f.scalar"]), "union")
        lean = diff.lean_verdicts(snapshot, CHECKER, diff.access.DEFAULT_CHECKER)
        self.assertEqual(lean["union"]["@f.scalar"][0], "rejected")
        self.assertEqual([d for d in diff.disagreements(verifier, lean) if d[1] == "@f.scalar"], [])

    def test_fixtures_list_what_lean_shape_does_not_state(self):
        # (a phi naming a block that does not branch to it: the verifier's rule, outside Lean's shape model)
        record, = diff.check_fixtures([ROOT / "tools/fixtures/typed_ir/invalid.tir"])
        kinds = {(d["kind"], d["function"]) for d in record["disagreements"]}
        self.assertIn(("verifier-rejects", "@a_phi_from_a_block_that_does_not_branch_there"), kinds)
        self.assertTrue(all(kind == "verifier-rejects" for kind, _ in kinds))


class ClosureCellGapTests(unittest.TestCase):
    """Mutations of a closure's union cell (tests/programs/language/closure_call_narrowed.py:
    union_isinstance's g tests its owner's int | str cell, calls cb and reads it again as a str),
    which the Lean union check rejects (test_lean_union_memory.py's
    test_a_closures_union_cell_is_read_in_its_domain is its side): g loading the cell's pointer
    from the word of cb's cell, the owner storing null or a raw word into the cell, the owner
    storing it only after g ran, and a cell ownedcells does not name. The verifier rejects only
    the last: it takes a cell's contents as its cast's type. None is a miscompilation of the
    program, which stores and loads the cell as the tests' originals do."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name) / "narrowed"
        cls.erased = inspect(ROOT / "tests/programs/language/closure_call_narrowed.py", directory)
        cls.raw = json.loads((directory / "typed-after.json").read_text())

    @staticmethod
    def operations(snapshot, symbol):
        fn = next(fn for fn in snapshot["functions"] if fn["symbol"] == symbol)
        return fn["blocks"][0]["operations"], [op for block in fn["blocks"] for op in block["operations"]]

    def cell_store(self, snapshot):
        # (the owner's store into the cell, through its &union[int,str] address)
        return next(op for op in self.operations(snapshot, "@f.union_isinstance")[1]
                    if op["op"] == "mem.store" and op["operands"][0]["type"] == "&union[int,str]")

    def mutate(self, snapshot, case):
        if case == "another word":
            next(op for op in self.operations(snapshot, "@c.4.1")[1]
                 if op["op"] == "mach.addr" and op["operands"][1]["value"] == "0")["operands"][1]["value"] = "1"
        elif case in {"null", "raw word"}:
            self.cell_store(snapshot)["operands"][1] = {"value": "null" if case == "null" else "5", "type": "union[int,str]"}
        elif case == "read before the store":
            entry = self.operations(snapshot, "@f.union_isinstance")[0]
            store = self.cell_store(snapshot)
            entry.remove(store)
            call = next(op for op in entry if op["op"] == "call" and op["text"] == "@c.4.1")
            entry.insert(entry.index(call) + 1, store)
        else:
            snapshot["lowering"]["functions"]["@c.4.1"]["ownedcells"] = []

    def test_lean_rejects_each_and_the_verifier_one(self):
        symbols = {"@c.4.1", "@f.union_isinstance"}
        self.assertEqual(diff.verifier_verdicts(copy.deepcopy(self.raw), symbols), dict.fromkeys(symbols))
        self.assertEqual(VerifierGapTests.union_status(self, copy.deepcopy(self.erased), "@c.4.1"), "accepted")
        for case in ("another word", "null", "raw word", "read before the store", "not owned"):
            with self.subTest(case=case):
                raw, erased = copy.deepcopy(self.raw), copy.deepcopy(self.erased)
                self.mutate(raw, case)
                self.mutate(erased, case)
                self.assertEqual(VerifierGapTests.union_status(self, erased, "@c.4.1"), "rejected")
                verdicts = diff.verifier_verdicts(raw, symbols)
                self.assertIsNone(verdicts["@f.union_isinstance"])
                if case == "not owned":
                    self.assertEqual(diff.category(verdicts["@c.4.1"]), "union")
                else:
                    self.assertIsNone(verdicts["@c.4.1"])


class VerifierGapTests(unittest.TestCase):
    """Two mutations of compiled IR that the Lean union check rejected while the compiler's
    verifier accepted them, gaps in its union proof that v0.15.0-alpha.2 closed: each side now
    rejects each. Neither was a miscompilation: the compiled programs test the tag again and yield
    boxes."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        directory = Path(cls.temp.name) / "generators"
        cls.generators = inspect(ROOT / "tools/lean_boundary/examples/generators.py", directory)
        cls.generators_raw = json.loads((directory / "typed-after.json").read_text())
        source = Path(cls.temp.name) / "union_items.py"
        source.write_text(generators.UNION_ITEMS)
        directory = Path(cls.temp.name) / "union_items"
        cls.items = inspect(source, directory)
        cls.items_raw = json.loads((directory / "typed-after.json").read_text())

    @staticmethod
    def function(snapshot, symbol):
        return next(fn for fn in snapshot["functions"] if fn["symbol"] == symbol)

    def union_status(self, snapshot, symbol):
        report, _ = diff.guards.check_all(snapshot, CHECKER)
        return next(r["status"] for r in report["records"] if r["function"] == symbol
                    and r.get("scope") != diff.guards.REMOVALS)

    def test_both_sides_forget_a_global_tag_across_a_suspension(self):
        # bump stores an int into the global state, suspends at gen.yield and tests state's tag
        # again before reading it. Without that test the read is unsafe, as a caller may store a
        # str while bump is suspended: the verifier kept the tag it knew before the suspension and
        # accepted, until alpha.2. (test_lean_generators.py's test_a_suspension_may_change_a_global
        # is the Lean side.)
        self.assertIsNone(diff.verifier_verdicts(copy.deepcopy(self.generators_raw), {"@f.bump.1"})["@f.bump.1"])
        self.assertEqual(self.union_status(copy.deepcopy(self.generators), "@f.bump.1"), "accepted")
        mutated = []
        for snapshot in (copy.deepcopy(self.generators_raw), copy.deepcopy(self.generators)):
            tests = generators.GeneratorTests.tag_tests(self.function(snapshot, "@f.bump.1"))
            self.assertEqual(len(tests), 1)
            generators.GeneratorTests.untest(tests[0])
            mutated.append(snapshot)
        raw, erased = mutated
        self.assertEqual(self.union_status(erased, "@f.bump.1"), "rejected")
        self.assertEqual(diff.category(diff.verifier_verdicts(raw, {"@f.bump.1"})["@f.bump.1"]), "union")

    def test_both_sides_reject_a_union_generator_yielding_no_box(self):
        # items, an Iterator[int | str], yields packed boxes, whose tags consume reads. A yield of
        # the str's raw word, or of a literal word, is no box of the union: the verifier accepted
        # both functions until alpha.2, and now rejects items. (test_lean_generators.py's
        # test_a_generator_yields_only_words_of_its_union is the Lean side.)
        for case in ("raw str word", "literal word"):
            with self.subTest(case=case):
                mutated = []
                for snapshot in (copy.deepcopy(self.items_raw), copy.deepcopy(self.items)):
                    items = self.function(snapshot, "@f.items.1")
                    producers = {f"%t{n}": op for block in items["blocks"] for op in block["operations"]
                                 for n in op["results"]}
                    yields = [op for block in items["blocks"] for op in block["operations"] if op["op"] == "gen.yield"]
                    box = producers[yields[1]["operands"][0]["value"]]
                    while not (box["op"] == "rt" and box["text"] == "ubox"):
                        box = producers[box["operands"][0]["value"]]  # (through its pack and casts)
                    word = box["operands"][1]["value"] if case == "raw str word" else "0"
                    yields[1]["operands"][0] = {"value": word, "type": "%slot"}
                    mutated.append(snapshot)
                raw, erased = mutated
                self.assertEqual(self.union_status(erased, "@f.consume"), "rejected")
                verdicts = diff.verifier_verdicts(raw, {"@f.items.1", "@f.consume"})
                self.assertEqual(diff.category(verdicts["@f.items.1"]), "union")


if __name__ == "__main__":
    unittest.main()
