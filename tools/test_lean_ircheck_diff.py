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


if __name__ == "__main__":
    unittest.main()
