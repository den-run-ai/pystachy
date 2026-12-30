"""Dynamic payload reads of a captured variable, which a closure loads from its cell.

A nested function or lambda that tests a captured Any value with isinstance() and then reads it
as the type it tested loads the variable's cell for the test and again for the read. The cell's
word is a location of its own: the read keeps the test's fact while nothing that may write a cell
runs between them. These controls compile CELLS, with the optimizer's passes and without them,
and corrupt its IR as a compiler bug could: a call that writes an object, a generator resumed, a
store into the cell or through another address, or into the function's own slot once its address
is stored, between the test and the read; an exception edge to code that reads the cell again
after a call that writes an object, as an invoke's unwind target or its block's handler; a test
of another cell; and the cell's owner reading it after a closure that rebinds it is called. Each
must be rejected.

Run with python3 -m unittest discover -s tools -p test_lean_boundary_cells.py.
"""
import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import check_lean_boundary as boundary

ROOT = Path(__file__).resolve().parent.parent
CHECKER = boundary.DEFAULT_CHECKER
if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1" and not CHECKER.is_file():
    raise RuntimeError("Lean checker is required; build tools/lean_boundary first")
CELLS = '''# pystachy: dynamic-any
from typing import Any


class Box:
    def __init__(self) -> None:
        self.v = 0


def pick(n) -> Any:
    return "s" + str(n) if n % 2 else n


def label() -> str:
    return "ab"


def poke(b: Box) -> str:
    b.v += 1
    return "cd"


def outer(n):
    s = pick(n)

    def inner(k):
        if isinstance(s, str):
            return len(s) + k
        return k
    return inner(0)


def as_lambda(n: int) -> int:
    s = pick(n)
    f = lambda k: len(s) + k if isinstance(s, str) else k
    return f(1)


def after_a_call(n: int, other: str) -> int:
    s = pick(n)

    def inner(k: int) -> int:
        if isinstance(s, str):
            t = len(label()) + len(other)
            return len(s) + k + t
        return k
    return inner(0)


def owner(n: int) -> int:
    s = pick(n)

    def rebind() -> None:
        nonlocal s
        s = 7

    if isinstance(s, str):
        k = len(s)
        rebind()
        return k + 1
    return 0


print(outer(1), outer(2), owner(1), owner(2))
print(as_lambda(3), as_lambda(4))
print(after_a_call(1, "xyz"), after_a_call(2, "xyz"), poke(Box()))
'''


def inspect(program, directory, optimizations=None):
    """The typed-after snapshot of program, compiled with PYSTACHY_OPT=optimizations if given."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
    env["PYSTACHY_HOME"] = str(ROOT)
    if optimizations is not None:
        env["PYSTACHY_OPT"] = optimizations
    result = subprocess.run([sys.executable, str(ROOT / "tools/inspect_compiler.py"), str(program),
                             "--output", str(directory), "--typed-after-only"],
                            cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    return boundary.read_snapshot(directory / "typed-after.json", boundary.MAX_PROGRAM_BYTES)[0]


def operation(kind, results=(), operands=(), targets=(), text="", typ=""):
    return {"op": kind, "type": typ, "text": text, "immediate": 0, "descriptor": "", "results": list(results),
            "operands": [{"value": value, "type": typed} for value, typed in operands], "targets": list(targets)}


@unittest.skipUnless(CHECKER.is_file(), "build tools/lean_boundary to run the Lean payload checker")
class ClosureCellTests(unittest.TestCase):
    OPTIMIZATIONS = None  # (the default passes)

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        source = Path(cls.temp.name) / "closure_cells.py"
        source.write_text(CELLS)
        cls.snapshot = inspect(source, Path(cls.temp.name) / "cells", cls.OPTIMIZATIONS)

    def readers(self, snapshot):
        """The closures that read a payload: inner of outer, the lambda, inner of after_a_call."""
        found = [fn for fn in snapshot["functions"] if fn["symbol"].startswith("@c.") and any(
            op["op"] == "dyn.payload" for block in fn["blocks"] for op in block["operations"])]
        self.assertEqual(len(found), 3)
        return found

    def status(self, snapshot, symbol):
        report, _ = boundary.check_all(snapshot, CHECKER)
        return next(r for r in report["functions"] if r["function"] == symbol)["status"]

    @staticmethod
    def own_words(snapshot, symbol):
        """The words of symbol's environment the frontend names as owned cells (IFn.ownedcells)."""
        return snapshot["lowering"]["functions"][symbol]["ownedcells"]

    def unowned(self, snapshot, symbol):
        """symbol's cells, as if a nested function also stored them (a nonlocal writer): no
        ownedcells, so a call may write them."""
        self.assertTrue(self.own_words(snapshot, symbol))
        snapshot["lowering"]["functions"][symbol]["ownedcells"] = []

    def calling_reader(self, snapshot):
        """after_a_call's inner, with the call of label between its test and its read."""
        fn = next(fn for fn in self.readers(snapshot) if any(
            op["op"] == "call" and op["text"] == "@f.label" for block in fn["blocks"] for op in block["operations"]))
        call = next(op for block in fn["blocks"] for op in block["operations"]
                    if op["op"] == "call" and op["text"] == "@f.label")
        block = next(block for block in fn["blocks"] if call in block["operations"])
        return fn, block, block["operations"].index(call)

    @staticmethod
    def pointers(fn):
        """The cell pointers fn loads from its environment, in order."""
        return [f"%t{op['results'][0]}" for block in fn["blocks"] for op in block["operations"]
                if op["op"] == "mach.load" and op["type"] == "%ptr"]

    def cell_loads(self, fn):
        """The dyn loads through a cell pointer: the test's, then the read's."""
        pointers = set(self.pointers(fn))
        return [op for block in fn["blocks"] for op in block["operations"]
                if op["op"] == "mem.load" and op["type"] == "dyn" and op["operands"][0]["value"] in pointers]

    def test_each_closure_read_keeps_its_cells_test(self):
        report, code = boundary.check_all(copy.deepcopy(self.snapshot), CHECKER)
        readers = {fn["symbol"] for fn in self.readers(self.snapshot)}
        records = [r for r in report["functions"] if r["function"] in readers]
        self.assertEqual(len(records), 3)
        self.assertEqual({r["status"] for r in records}, {"accepted"}, records)
        self.assertEqual(code, 0)

    def test_a_call_that_writes_an_object_between_test_and_read_rejects(self):
        # (of a cell a nested function may also store: not owned)
        snapshot = copy.deepcopy(self.snapshot)
        fn, block, at = self.calling_reader(snapshot)
        self.unowned(snapshot, fn["symbol"])
        self.assertEqual(self.status(copy.deepcopy(snapshot), fn["symbol"]), "accepted")
        block["operations"][at]["text"] = "@f.poke"  # (its body stores b.v)
        self.assertEqual(self.status(snapshot, fn["symbol"]), "rejected")

    def resumed(self, snapshot):
        """A gen.resume after after_a_call's inner's call of label, between its test and read."""
        fn, block, at = self.calling_reader(snapshot)
        handle = block["operations"][at]["results"][0]
        block["operations"].insert(at + 1, {"op": "gen.resume", "type": "%slot", "text": "", "immediate": 0,
                                            "descriptor": "", "results": [9001],
                                            "operands": [{"value": f"%t{handle}", "type": "%ptr"}], "targets": []})
        return fn

    def test_a_generator_resumed_between_test_and_read_rejects(self):
        # (of a cell a nested function may also store: not owned)
        snapshot = copy.deepcopy(self.snapshot)
        fn = self.resumed(snapshot)
        self.unowned(snapshot, fn["symbol"])
        self.assertEqual(self.status(snapshot, fn["symbol"]), "rejected")

    def test_an_owned_cell_keeps_its_test_across_a_call(self):
        # A cell only its owner stores, which cannot run during the closure's calls (ownedcells),
        # keeps its test's fact across a call that writes objects and a generator's resumption, as
        # the typed-IR proofs keep it. Named another word, or not named, it does not.
        snapshot = copy.deepcopy(self.snapshot)
        fn, block, at = self.calling_reader(snapshot)
        pointer = self.cell_loads(fn)[0]["operands"][0]["value"]
        producers = {f"%t{n}": op for b in fn["blocks"] for op in b["operations"] for n in op["results"]}
        word = int(producers[producers[pointer]["operands"][0]["value"]]["operands"][1]["value"])
        self.assertIn(word, self.own_words(snapshot, fn["symbol"]))
        block["operations"][at]["text"] = "@f.poke"
        self.assertEqual(self.status(copy.deepcopy(snapshot), fn["symbol"]), "accepted")
        resumed = copy.deepcopy(self.snapshot)
        self.assertEqual(self.status(resumed, self.resumed(resumed)["symbol"]), "accepted")
        for case, words in (("another word", [word + 7]), ("none", [])):
            with self.subTest(case=case):
                named = copy.deepcopy(snapshot)
                named["lowering"]["functions"][fn["symbol"]]["ownedcells"] = words
                self.assertEqual(self.status(named, fn["symbol"]), "rejected")

    def test_an_env_slot_given_another_environment_owns_no_cell(self):
        # ownedcells names words of the closure's own environment, the env parameter its entry
        # stores into the env slot. Once the slot is given another environment (one loaded from
        # memory: here, word 0 of its own), the cells loaded from it are not owned: a call
        # between the test and the read may write them.
        snapshot = copy.deepcopy(self.snapshot)
        fn, block, at = self.calling_reader(snapshot)
        block["operations"][at]["text"] = "@f.poke"
        self.assertEqual(self.status(copy.deepcopy(snapshot), fn["symbol"]), "accepted")
        entry = fn["blocks"][0]["operations"]
        store = next(op for op in entry if op["op"] == "mem.store" and op["operands"][1]["value"] == "%a0")
        slot = store["operands"][0]["value"]
        entry[entry.index(store) + 1:entry.index(store) + 1] = [
            operation("mem.load", [9100], [(slot, "&env")], typ="env"),
            operation("mach.addr", [9101], [("%t9100", "%ptr"), ("0", "int")], text="int", typ="%ptr"),
            operation("mach.load", [9102], [("%t9101", "%ptr")], typ="env"),
            operation("mem.store", [], [(slot, "&env"), ("%t9102", "env")])]
        self.assertEqual(self.status(snapshot, fn["symbol"]), "rejected")

    def test_a_store_into_the_cell_or_through_another_address_rejects(self):
        for case in ("the cell", "a raw address"):
            with self.subTest(case=case):
                snapshot = copy.deepcopy(self.snapshot)
                fn, block, at = self.calling_reader(snapshot)
                cell = self.cell_loads(fn)[0]["operands"][0]["value"]
                stored = {"op": "call", "type": "dyn", "text": "@f.pick", "immediate": 0, "descriptor": "",
                          "results": [9002], "operands": [{"value": "1", "type": "int"}], "targets": []}
                store = ({"op": "mem.store", "type": "", "text": "", "immediate": 0, "descriptor": "", "results": [],
                          "operands": [{"value": cell, "type": "&dyn"}, {"value": "%t9002", "type": "dyn"}],
                          "targets": []} if case == "the cell" else
                         {"op": "mach.store", "type": "", "text": "", "immediate": 0, "descriptor": "", "results": [],
                          "operands": [{"value": next(f"%t{op['results'][0]}" for b in fn["blocks"]
                                                      for op in b["operations"] if op["op"] == "mach.addr"),
                                        "type": "%ptr"}, {"value": "0", "type": "int"}],
                          "targets": []})
                # (the raw store alone: the call of pick makes the cell's new value, not the write)
                block["operations"][at + 1:at + 1] = [stored, store] if case == "the cell" else [store]
                self.assertEqual(self.status(snapshot, fn["symbol"]), "rejected")

    def test_a_store_into_the_functions_own_slot_keeps_the_proof_unless_its_address_is_stored(self):
        # The cell existed before the closure was called, so it is none of the closure's own stack
        # slots, even one whose address escapes into a call: a store into that slot leaves the cell.
        # Once the function stores a slot's address into memory, a cell may be that slot.
        for stores_address in (False, True):
            with self.subTest(stores_address=stores_address):
                snapshot = copy.deepcopy(self.snapshot)
                fn, block, at = self.calling_reader(snapshot)
                slot = next(op["operands"][0]["value"] for b in fn["blocks"] for op in b["operations"]
                            if op["op"] == "mem.store" and op["operands"][0]["type"] == "&dyn"
                            and not op["operands"][0]["value"].startswith(("%t", "%idret")))
                escape = {"op": "call", "type": "str", "text": "@f.label", "immediate": 0, "descriptor": "",
                          "results": [9003], "operands": [{"value": slot, "type": "%ptr"}], "targets": []}
                store = {"op": "mem.store", "type": "", "text": "", "immediate": 0, "descriptor": "", "results": [],
                         "operands": [{"value": slot, "type": "&dyn"}, {"value": "null", "type": "dyn"}], "targets": []}
                block["operations"][at + 1:at + 1] = [escape, store]
                if stores_address:
                    word = next(f"%t{op['results'][0]}" for b in fn["blocks"] for op in b["operations"]
                                if op["op"] == "mach.addr")
                    entry = fn["blocks"][0]["operations"]
                    defined = next(i for i, op in enumerate(entry) if op["op"] == "mach.addr") + 1
                    entry.insert(defined, {"op": "mach.store", "type": "", "text": "", "immediate": 0, "descriptor": "",
                                           "results": [], "operands": [{"value": word, "type": "%ptr"},
                                                                       {"value": slot, "type": "%ptr"}], "targets": []})
                self.assertEqual(self.status(snapshot, fn["symbol"]), "rejected" if stores_address else "accepted")

    def unwind_case(self, form, callee):
        """after_a_call's inner with its call of label replaced by callee and given an exception edge
        (form: "invoke", the call's own unwind target, or "handler", its block's) to a landing block
        whose code reads the payload of the cell's box again."""
        snapshot = copy.deepcopy(self.snapshot)
        fn, block, at = self.calling_reader(snapshot)
        cell = self.cell_loads(fn)[0]["operands"][0]["value"]
        call = block["operations"][at]
        call["text"] = callee
        landing = {"label": "LX1", "handler": "", "operations": [
            operation("landing", [9301, 9302], typ="exc", targets=["LX2"])]}
        reread = {"label": "LX2", "handler": "", "operations": [
            operation("mem.load", [9303], [(cell, "&dyn")], typ="dyn"),
            operation("dyn.payload", [9304, 9305], [("%t9303", "dyn")], text="str", typ="*str"),
            operation("ret.none")]}
        if form == "invoke":
            rest = {"label": "LX3", "handler": block["handler"], "operations": block["operations"][at + 1:]}
            block["operations"][at + 1:] = []
            call["targets"] = ["LX3", "LX1"]
            fn["blocks"] += [rest, landing, reread]
        else:
            block["handler"] = "LX1"
            fn["blocks"] += [landing, reread]
        return snapshot, fn["symbol"]

    def test_an_exception_edge_after_a_write_reaches_the_handler_without_the_cells_test(self):
        # A call that writes an object may write a cell that is not owned and then raise: its edge
        # to the handler, as an invoke's unwind target or its block's handler, gives the cell an
        # unknown tag too, while a call that writes nothing keeps the test's fact on that edge.
        for form in ("invoke", "handler"):
            for callee, status in (("@f.label", "accepted"), ("@f.poke", "rejected")):
                with self.subTest(form=form, callee=callee):
                    snapshot, symbol = self.unwind_case(form, callee)
                    self.unowned(snapshot, symbol)
                    self.assertEqual(self.status(snapshot, symbol), status)

    def test_the_cells_owner_reading_it_after_a_closure_rebinds_it_rejects(self):
        # owner keeps s in a cell it allocates; rebind, called between the test and the second
        # read, stores into it. Read as the str the test found, the second read is rejected: the
        # owner's own cell has no location, and the call may write it.
        snapshot = copy.deepcopy(self.snapshot)
        fn = next(fn for fn in snapshot["functions"] if fn["symbol"].startswith("@f.owner"))
        reads = [(block, offset) for block in fn["blocks"] for offset, op in enumerate(block["operations"])
                 if op["op"] == "call" and op["text"] == "@dyn.len"]
        self.assertEqual(len(reads), 1)
        block, offset = reads[0]
        self.assertTrue(any(op["op"] == "call" and op["text"].startswith("@c.") for op in block["operations"][offset:]))
        rebind = next(i for i, op in enumerate(block["operations"]) if op["op"] == "call" and op["text"].startswith("@c."))
        loaded = block["operations"][offset]["operands"][0]
        block["operations"][rebind + 1:rebind + 1] = [
            operation("mem.load", [9401], [(next(op["operands"][0]["value"] for op in block["operations"]
                                                if op["op"] == "mem.load" and op["results"]
                                                and f"%t{op['results'][0]}" == loaded["value"]), "&dyn")], typ="dyn"),
            operation("dyn.payload", [9402, 9403], [("%t9401", "dyn")], text="str", typ="*str")]
        self.assertEqual(self.status(snapshot, fn["symbol"]), "rejected")

    def test_a_test_of_another_cell_does_not_guard_the_read(self):
        # (after_a_call's inner takes two cells, s and other: its test loaded from other's)
        snapshot = copy.deepcopy(self.snapshot)
        fn, _, _ = self.calling_reader(snapshot)
        pointers = self.pointers(fn)
        self.assertEqual(len(pointers), 2)
        test, read = self.cell_loads(fn)
        self.assertEqual(test["operands"][0]["value"], read["operands"][0]["value"])
        other = next(pointer for pointer in pointers if pointer != test["operands"][0]["value"])
        test["operands"][0]["value"] = other
        self.assertEqual(self.status(snapshot, fn["symbol"]), "rejected")


class UnoptimizedClosureCellTests(ClosureCellTests):
    """The same reads and corruptions as the compiler emits them with every pass off."""
    OPTIMIZATIONS = "-all"


if __name__ == "__main__":
    unittest.main()
