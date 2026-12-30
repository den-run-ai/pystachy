"""Field initialization: each field a class's code reads without an "is assigned" flag test is
assigned before that code can see an object under construction (check_lean_fields).

Each refutation corrupts actual compiler IR of examples/field_init.py, or its class layouts, as
a compiler bug could; Lean must reject it, or the adapter refuse it, while the original stays
proved. The layout refutation is the shape of a bug these checks found: an exception subclass's
class variable gave a field of its base a flag that the base's code, which read the field
unflagged, never tested.
"""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import check_lean_boundary as boundary
import check_lean_fields as fields
from test_lean_boundary import instruction

ROOT = Path(__file__).resolve().parent.parent
CHECKER = boundary.DEFAULT_CHECKER
EXAMPLE = ROOT / "tools/lean_boundary/examples/field_init.py"


def inspect(program, directory):
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
    env["PYSTACHY_HOME"] = str(ROOT)
    result = subprocess.run([sys.executable, str(ROOT / "tools/inspect_compiler.py"), str(program),
                             "--output", str(directory), "--guard-evidence", "--typed-after-only"],
                            cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    return boundary.read_snapshot((directory / "typed-after.json"), boundary.MAX_PROGRAM_BYTES)[0]


class FieldInitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for field initialization controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        with tempfile.TemporaryDirectory() as temporary:
            cls.snapshot = inspect(EXAMPLE, Path(temporary) / "fields")

    def sample(self):
        return copy.deepcopy(self.snapshot)

    @staticmethod
    def function(snapshot, symbol):
        return next(fn for fn in snapshot["functions"] if fn["symbol"] == symbol)

    @staticmethod
    def statuses(snapshot):
        results, contracts = fields.check_all(snapshot, CHECKER)
        return {r["function"]: r for r in results}, contracts

    @staticmethod
    def remove(function, predicate):
        """Delete the first operation predicate(block, operation) selects; return it."""
        for block in function["blocks"]:
            for offset, op in enumerate(block["operations"]):
                if predicate(block, op):
                    return block["operations"].pop(offset)
        raise AssertionError("no such operation")

    def test_example_proves_every_construction(self):
        results, contracts = self.statuses(self.sample())
        self.assertEqual({name for name, r in results.items() if r["status"] != "accepted"}, set(), results)
        totals = {kind: sum(r["counts"][kind] for r in results.values()) for kind in fields.KINDS}
        for kind in fields.KINDS:
            self.assertGreater(totals[kind], 0, kind)
        layouts = self.snapshot["class_layouts"]
        point = layouts["Point"]["fields"]
        pre, post, leaks = contracts[("@m.Point.__init__", 0)]
        # (the class attribute's default is stored first; __init__ assigns every unflagged field)
        self.assertEqual(pre, {point.index("scale")})
        self.assertEqual(post, {point.index(f) for f in ("scale", "x", "y", "name")})
        self.assertFalse(leaks)
        # (fmt, given CodeError's object before AppError.__init__ ran, reads none of its fields)
        self.assertIn("msg", layouts["AppError"]["flags"])
        self.assertEqual(results["@f.chain"]["status"], "accepted")

    def test_corruptions_are_rejected(self):
        def no_store(snapshot):  # __init__ forgets self.y
            init = self.function(snapshot, "@m.Point.__init__")
            y = snapshot["class_layouts"]["Point"]["fields"].index("y")
            addresses = {f"%t{op['results'][0]}" for b in init["blocks"] for op in b["operations"]
                         if op["op"] == "field.addr" and op["immediate"] == y}
            self.remove(init, lambda b, op: op["op"] == "mem.store" and op["operands"][0]["value"] in addresses)
            return "@f.either"

        def no_init(snapshot):  # an object escapes that no __init__ was given
            self.remove(self.function(snapshot, "@f.either"),
                        lambda b, op: op["op"] == "call" and op["text"] == "@m.Point.__init__")
            return "@f.either"

        def no_default(snapshot):  # the class attribute's default, which __init__ reads, not stored
            either = self.function(snapshot, "@f.either")
            address = next(f"%t{op['results'][0]}" for b in either["blocks"] for op in b["operations"]
                           if op["op"] == "field.addr" and op["immediate"] == 0)
            self.remove(either, lambda b, op: op["op"] == "mem.store" and op["operands"][0]["value"] == address)
            return "@f.either"

        def no_class_tag(snapshot):  # a Square, which areas() dispatches on, without its class tag
            main = self.function(snapshot, "@main.init")
            allocations = [f"%t{op['results'][0]}" for b in main["blocks"] for op in b["operations"]
                           if op["op"] == "alloc.fixed" and op["type"] == "Square"]
            self.remove(main, lambda b, op: op["op"] == "mach.store" and op["operands"][0]["value"] == allocations[-1])
            return "@main.init"

        def unflagged_base(snapshot):  # (the bug) AppError's code reads msg, which Labeled never assigns
            snapshot["class_layouts"]["AppError"]["flags"].pop("msg")
            return "@main.init"

        def chain_without_init(snapshot):  # each node escapes, into the next one, before __init__
            self.remove(self.function(snapshot, "@f.chain"),
                        lambda b, op: op["op"] == "call" and op["text"] == "@m.Node.__init__")
            return "@f.chain"

        def read_before_store(snapshot):  # self.name reads self.x, which __init__ no longer stores
            init = self.function(snapshot, "@m.Point.__init__")
            x = snapshot["class_layouts"]["Point"]["fields"].index("x")
            addresses = {f"%t{op['results'][0]}" for b in init["blocks"] for op in b["operations"]
                         if op["op"] == "field.addr" and op["immediate"] == x}
            self.remove(init, lambda b, op: op["op"] == "mem.store" and op["operands"][0]["value"] in addresses)
            return "@m.Point.__init__"

        def flag_before_field(snapshot):  # hasattr would find table assigned before it is
            init = self.function(snapshot, "@m.Memo.__init__")
            flag = snapshot["class_layouts"]["Memo"]["flags"]["table"]
            for block in init["blocks"]:
                ops = block["operations"]
                addresses = {f"%t{op['results'][0]}": op["immediate"] for op in ops if op["op"] == "field.addr"}
                stores = [i for i, op in enumerate(ops) if op["op"] == "mem.store" and op["operands"][0]["value"] in addresses]
                if len(stores) == 2 and addresses[ops[stores[1]]["operands"][0]["value"]] == flag:
                    # (the flag's address and store, moved before the field's store)
                    address = next(i for i, op in enumerate(ops) if op["op"] == "field.addr" and op["immediate"] == flag)
                    moved = [ops[address], ops[stores[1]]]
                    del ops[stores[1]], ops[address]
                    ops[stores[0]:stores[0]] = moved
                    return "@m.Memo.__init__"
            raise AssertionError("no field and flag stores")

        def field_store(snapshot, symbol, cls, name):
            """The store of a field of class cls in function symbol, removed."""
            init = self.function(snapshot, symbol)
            index = snapshot["class_layouts"][cls]["fields"].index(name)
            addresses = {f"%t{op['results'][0]}" for b in init["blocks"] for op in b["operations"]
                         if op["op"] == "field.addr" and op["immediate"] == index}
            self.remove(init, lambda b, op: op["op"] == "mem.store" and op["operands"][0]["value"] in addresses)

        def span(snapshot):
            """Gauge.__init__'s def, and where it loads self from its cell."""
            symbol = next(op["text"] for b in self.function(snapshot, "@m.Gauge.__init__")["blocks"]
                          for op in b["operations"] if op["op"] == "call" and op["text"].startswith("@c."))
            fn = self.function(snapshot, symbol)
            block = fn["blocks"][0]
            offset = next(i for i, op in enumerate(block["operations"]) if op["op"] == "mem.load" and op["type"] == "Gauge")
            return block, offset

        def closure_before_store(snapshot):  # span(), called by __init__, reads low before it is assigned
            field_store(snapshot, "@m.Gauge.__init__", "Gauge", "low")
            return "@m.Gauge.__init__"

        def escapes_before_store(snapshot):  # the lambda escapes, into log, before self.name is assigned
            field_store(snapshot, "@m.Watch.__init__", "Watch", "name")
            return "@m.Watch.__init__"

        def closure_rebinds_self(snapshot):  # span() assigns its cell: __init__'s later stores may miss self
            block, offset = span(snapshot)
            cell = block["operations"][offset]["operands"][0]["value"]
            block["operations"].insert(offset + 1, {"op": "mem.store", "type": "", "text": "", "immediate": 0, "descriptor": "",
                                                    "results": [], "targets": [], "operands": [
                                                        {"value": cell, "type": "*Gauge"}, {"value": "null", "type": "Gauge"}]})
            return "@main.init"

        def closure_lets_self_escape(snapshot):  # span() passes self on before __init__ assigns width
            block, offset = span(snapshot)
            obj = f"%t{block['operations'][offset]['results'][0]}"
            block["operations"].insert(offset + 1, {"op": "call", "type": "int", "text": "@m.Gauge.total", "immediate": 0,
                                                    "descriptor": "", "results": [9001], "targets": [],
                                                    "operands": [{"value": obj, "type": "Gauge"}]})
            return "@m.Gauge.__init__"

        def published_cell_store(snapshot):  # after the lambda escapes, its cell takes an object under construction
            ops = self.function(snapshot, "@m.Watch.__init__")["blocks"][0]["operations"]
            cell = next(op["operands"][0]["value"] for op in ops if op["op"] == "mem.store" and op["operands"][1]["value"] == "%a0")
            ops[len(ops) - 1:len(ops) - 1] = [
                {"op": "alloc.fixed", "type": "Watch", "text": "", "immediate": 0, "descriptor": "", "results": [9002],
                 "operands": [], "targets": []},
                {"op": "mem.store", "type": "", "text": "", "immediate": 0, "descriptor": "", "results": [], "targets": [],
                 "operands": [{"value": cell, "type": "*Watch"}, {"value": "%t9002", "type": "Watch"}]}]
            return "@m.Watch.__init__"

        def callable_before_store(snapshot):  # the Callable lambda, called by __init__, reads code before it is assigned
            field_store(snapshot, "@m.Ticket.__init__", "Ticket", "code")
            return "@m.Ticket.__init__"

        def adapter_does_more(snapshot):  # the lambda's adapter also uses the environment otherwise: not followed
            adapter = next(op["operands"][1]["value"] for b in self.function(snapshot, "@m.Ticket.__init__")["blocks"]
                           for op in b["operations"] if op["op"] == "mach.store"
                           and op["operands"][1]["value"].startswith("@cv."))
            ops = self.function(snapshot, adapter)["blocks"][0]["operations"]
            offset = next(i for i, op in enumerate(ops) if op["op"] == "mem.load")
            ops.insert(offset + 1, {"op": "ptr.cmp", "type": "bool", "text": "==", "immediate": 0, "descriptor": "",
                                    "results": [9003], "targets": [], "operands": [
                                        {"value": f"%t{ops[offset]['results'][0]}", "type": "%ptr"},
                                        {"value": "null", "type": "None"}]})
            return "@m.Ticket.__init__"

        def operation(kind, typ, operands, results=(), targets=()):
            return {"op": kind, "type": typ, "text": "", "immediate": 0, "descriptor": "", "results": list(results),
                    "targets": list(targets), "operands": [{"value": v, "type": t} for v, t in operands]}

        def address_through_slot(snapshot):  # __init__ reads self.x, before storing it, through a slot
            init = self.function(snapshot, "@m.Point.__init__")
            x = snapshot["class_layouts"]["Point"]["fields"].index("x")
            ops = init["blocks"][0]["operations"]
            obj = next(op for op in ops if op["op"] == "mem.load" and op["type"] == "Point")
            init["slots"].append(dict(copy.deepcopy(init["slots"][0]), type="&int", text="h", results=[9102]))
            address = dict(operation("field.addr", "&int", [(f"%t{obj['results'][0]}", "Point")], [9101]), immediate=x)
            at = ops.index(obj) + 1
            ops[at:at] = [address, operation("mem.store", "", [("%h.9102", "&&int"), ("%t9101", "&int")]),
                          operation("mem.load", "&int", [("%h.9102", "&&int")], [9103]),
                          operation("mem.load", "int", [("%t9103", "&int")], [9104])]
            return "@m.Point.__init__"

        def address_through_phi(snapshot):  # __init__ reads self.name, before storing it, through a join
            init = self.function(snapshot, "@m.Point.__init__")
            name = snapshot["class_layouts"]["Point"]["fields"].index("name")
            entry = init["blocks"][0]["operations"]
            obj = next(op for op in entry if op["op"] == "mem.load" and op["type"] == "Point")
            entry.insert(entry.index(obj) + 1, dict(operation(
                "field.addr", "&str", [(f"%t{obj['results'][0]}", "Point")], [9111]), immediate=name))
            successors = {b["label"]: b["operations"][-1]["targets"] for b in init["blocks"]}
            join = next(b for b in init["blocks"] if sum(b["label"] in t for t in successors.values()) == 2
                        and b["operations"][0]["op"] != "phi")
            incoming = [label for label, targets in successors.items() if join["label"] in targets]
            join["operations"][0:0] = [
                operation("phi", "&str", [("%t9111", "&str")] * len(incoming), [9112], incoming),
                operation("mem.load", "str", [("%t9112", "&str")], [9113])]
            return "@m.Point.__init__"

        for corruption in (no_store, no_init, no_default, no_class_tag, unflagged_base, chain_without_init,
                           read_before_store, flag_before_field, closure_before_store, escapes_before_store,
                           closure_rebinds_self, closure_lets_self_escape, published_cell_store,
                           callable_before_store, adapter_does_more, address_through_slot, address_through_phi):
            with self.subTest(corruption=corruption.__name__):
                snapshot = self.sample()
                name = corruption(snapshot)
                results, _ = self.statuses(snapshot)
                self.assertEqual(results[name]["status"], "rejected", results[name])

    def test_each_admitted_use_has_a_control(self):
        # Each use the model admits without an escape, or reads as assigning a field, is bounded:
        # the accepted form stays proved, and the variant past its bound is rejected (#1729).
        def at(fn, predicate):
            """(block, offset) of the first operation predicate(op) selects."""
            return next((b, i) for b in fn["blocks"] for i, op in enumerate(b["operations"]) if predicate(op))

        def either_point(snapshot):
            """@f.either, and its first Point's block and allocation (before __init__ runs)."""
            fn = self.function(snapshot, "@f.either")
            block, offset = at(fn, lambda op: op["op"] == "alloc.fixed" and op["type"] == "Point")
            return fn, block, offset, f"%t{block['operations'][offset]['results'][0]}"

        def private_slot(snapshot, taken):  # a slot that only loads and stores use holds a copy
            fn, block, offset, obj = either_point(snapshot)
            slot = next(f"%{op['text']}.{op['results'][0]}" for op in fn["slots"] if op["text"] == "p")
            block["operations"].insert(offset + 1, instruction("mem.store", operands=[(slot, "&Point"), (obj, "Point")]))
            if taken:  # (its address used otherwise: the store publishes the object)
                block["operations"].insert(offset + 2, instruction("ptr.cmp", "bool", "==", results=[9101],
                                                                   operands=[(slot, "&Point"), ("null", "None")]))
            return "@f.either"

        def select_escape(snapshot, chosen):  # a select's result may be either operand
            fn, block, offset, obj = either_point(snapshot)
            block["operations"][offset + 1:offset + 1] = [
                instruction("select", "Point", results=[9102], operands=[("%a0", "bool"), (obj, "Point"), ("null", "None")]),
                instruction("mach.store", operands=[("@g.leaked", "%ptr"), ("%t9102" if chosen else "null", "%ptr")])]
            return "@f.either"

        def keep_use(snapshot, stored):  # a keep holds the object until there and lets it escape nowhere
            fn, block, offset, obj = either_point(snapshot)
            block["operations"].insert(offset + 1, instruction("keep", operands=[(obj, "Point")]))
            if stored:  # (the object stored where other code reaches it: an escape)
                block["operations"].insert(offset + 2, instruction("mach.store", operands=[("@g.leaked", "%ptr"), (obj, "%ptr")]))
            return "@f.either"

        def tag_read(snapshot, after):  # a raw read at word 0 reads the class tag
            main = self.function(snapshot, "@main.init")
            block, offset = at(main, lambda op: op["op"] == "alloc.fixed" and op["type"] == "Square")
            obj = f"%t{block['operations'][offset]['results'][0]}"
            self.assertEqual(block["operations"][offset + 1]["op"], "mach.store")
            block["operations"].insert(offset + (2 if after else 1),
                                       instruction("mach.load", "int", results=[9103], operands=[(obj, "%ptr")]))
            return "@main.init"

        def flag_branch(snapshot, swapped):  # a flag test assigns its field on the branch that finds it set
            init = self.function(snapshot, "@m.Memo.__init__")
            block, offset = at(init, lambda op: op["op"] == "cbr" and op["operands"][0]["value"] != "true")
            if swapped:
                op = block["operations"][offset]
                op["targets"] = op["targets"][::-1]
            return "@m.Memo.__init__"

        def hasattr_field(snapshot, dropped):  # a field whose flag only hasattr tests is read unflagged
            if dropped:  # (the table and its flag no longer stored: get's read of table finds it unset)
                init = self.function(snapshot, "@m.Memo.__init__")
                for typ in ("dict[int,int]", "bool"):
                    self.remove(init, lambda b, op, typ=typ: b["label"] != "entry" and op["op"] == "mem.store"
                                and op["operands"][1]["type"] == typ)
            return "@m.Memo.__init__"

        def exception_class(snapshot, dropped):  # an exception's hidden fields are read unflagged
            # (its " cls", which only the allocation stores: AppError.__init__ stores " str" again)
            if dropped:
                main = self.function(snapshot, "@main.init")
                block, offset = at(main, lambda op: op["op"] == "alloc.fixed" and op["type"] == "CodeError")
                obj = f"%t{block['operations'][offset]['results'][0]}"
                text = snapshot["class_layouts"]["CodeError"]["fields"].index(" cls")
                address = next(f"%t{op['results'][0]}" for op in block["operations"] if op["op"] == "field.addr"
                               and op["operands"][0]["value"] == obj and op["immediate"] == text)
                self.remove(main, lambda b, op: op["op"] == "mem.store" and op["operands"][0]["value"] == address)
            return "@main.init"

        for control, kind in ((private_slot, "escapes"), (select_escape, "escapes"), (keep_use, "escapes"), (tag_read, "reads"),
                              (flag_branch, "reads"), (hasattr_field, "reads"), (exception_class, "escapes")):
            for bounded in (False, True):
                with self.subTest(control=control.__name__, past_bound=bounded):
                    snapshot = self.sample()
                    name = control(snapshot, not bounded if control is tag_read else bounded)
                    result = self.statuses(snapshot)[0][name]
                    self.assertEqual(result["status"], "rejected" if bounded else "accepted", result)
                    if bounded:  # (by the obligation the bound names, not another the corruption breaks)
                        self.assertEqual(result["why"]["site"][2], kind, result)

    def test_subclass_header_writes_preserve_uninitialized_fields(self):
        for base, words in (("list[str]", 4), ("dict[str, int]", 12)):
            with self.subTest(base=base), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "subclass.py"
                source.write_text(f"class Box({base}):\n    def __init__(self, label: str) -> None:\n"
                                  "        self.label = label\n\nprint(Box('ok').label)\n")
                reference = inspect(source, root / "snapshot")
                # The header words are the subclass's hidden typed fields (" list.0", ...), which
                # main.init copies from a fresh list or dict by field.addr and mem.store (#1675).
                for mode in ("header", "raw header", "label read", "escaped address", "missing init"):
                    with self.subTest(mode=mode):
                        snapshot = copy.deepcopy(reference)
                        fn = self.function(snapshot, "@main.init")
                        operations = fn["blocks"][0]["operations"]
                        obj = next(f"%t{op['results'][0]}" for op in operations if op["op"] == "alloc.fixed")
                        pos = next(i for i, op in enumerate(operations)
                                   if op["op"] == "field.addr" and op["operands"][0]["value"] == obj)
                        dest = f"%t{operations[pos]['results'][0]}"
                        store = next(i for i in range(pos + 1, len(operations))
                                     if operations[i]["op"] == "mem.store"
                                     and operations[i]["operands"][0]["value"] == dest)
                        if mode == "raw header":
                            # The obsolete raw-header exception admitted this use while label
                            # was unassigned. Typed headers need no exception; raw ones escape.
                            address = instruction("mach.addr", "%ptr", results=[1000],
                                                  operands=[(obj, "%ptr"), ("0", "int")])
                            address["text"] = "int"
                            operations[pos:pos] = [address, instruction("mach.store", operands=[
                                ("%t1000", "%ptr"), ("0", "int")])]
                        elif mode == "label read":  # the header writes leave label unset until __init__
                            call = next(i for i, op in enumerate(operations)
                                        if op["op"] == "call" and op["text"] == "@m.Box.__init__")
                            label = instruction("field.addr", "&str", results=[1000], operands=[(obj, "Box")])
                            label["immediate"] = words
                            operations[call:call] = [label, instruction("mem.load", "str", results=[1001],
                                                                        operands=[("%t1000", "&str")])]
                        elif mode == "escaped address":
                            operations.insert(store + 1, instruction("mach.store", operands=[
                                ("@g.leaked", "%ptr"), (dest, "%ptr")]))
                        elif mode == "missing init":
                            self.remove(fn, lambda _, op: op["op"] == "call" and op["text"] == "@m.Box.__init__")
                        result = self.statuses(snapshot)[0]["@main.init"]
                        self.assertEqual(result["status"], "accepted" if mode == "header" else "rejected", result)

    def test_subclass_header_words_are_field_obligations(self):
        # A list or dict subclass's header words are fields its runtime reads unflagged: the
        # object escapes (to a global and to append) only once each is stored (#1729)
        for base, words in (("list[str]", 4), ("dict[str, int]", 12)):
            with self.subTest(base=base), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "subclass.py"
                source.write_text(f"class Box({base}):\n    def __init__(self, label: str) -> None:\n"
                                  "        self.label = label\n\nbox = Box('ok')\nprint(len(box), box.label)\n")
                reference = inspect(source, root / "snapshot")
                for mode in ("header", "missing header store", "header read before store", "header store to label"):
                    with self.subTest(mode=mode):
                        snapshot = copy.deepcopy(reference)
                        fn = self.function(snapshot, "@main.init")
                        operations = fn["blocks"][0]["operations"]
                        obj = next(f"%t{op['results'][0]}" for op in operations if op["op"] == "alloc.fixed")
                        addresses = [i for i, op in enumerate(operations)
                                     if op["op"] == "field.addr" and op["operands"][0]["value"] == obj]
                        self.assertEqual([operations[i]["immediate"] for i in addresses[:words]], list(range(words)))
                        pos = addresses[0]
                        dest = f"%t{operations[pos]['results'][0]}"
                        store = next(i for i in range(pos + 1, len(operations))
                                     if operations[i]["op"] == "mem.store"
                                     and operations[i]["operands"][0]["value"] == dest)
                        if mode == "missing header store":
                            del operations[store]
                        elif mode == "header read before store":
                            word = operations[pos]["type"]
                            operations.insert(store, instruction("mem.load", word[1:], results=[1000],
                                                                 operands=[(dest, word)]))
                        elif mode == "header store to label":
                            operations[pos]["immediate"] = words
                        result = self.statuses(snapshot)[0]["@main.init"]
                        self.assertEqual(result["status"], "accepted" if mode == "header" else "rejected", result)

    def test_each_call_meets_its_contract(self):
        # (Python infers contracts; Lean checks every call against its callee's: a closure's
        # pre-condition that also demands width, which __init__ assigns after the call)
        original = fields.infer_contracts

        def tampered(ctx, proved, refused=frozenset()):
            contracts, wanted = original(ctx, proved, refused)
            width = ctx.layouts["Gauge"]["fields"].index("width")
            for (symbol, position), (pre, post, leaks) in list(contracts.items()):
                if position == "env0" and ctx.position_class(ctx.functions[symbol], position) == "Gauge":
                    contracts[(symbol, position)] = (pre | {width}, post, leaks)
            return contracts, wanted
        fields.infer_contracts = tampered
        try:
            results, _ = self.statuses(self.sample())
        finally:
            fields.infer_contracts = original
        self.assertEqual(results["@m.Gauge.__init__"]["status"], "rejected", results["@m.Gauge.__init__"])

    def test_none_parameters_do_not_shift_call_contracts(self):
        # None takes no call operand. touch assigns a.x, so only a may arrive without
        # __init__; its contract must never justify passing an uninitialized b.
        program = """class C:
    def __init__(self) -> None:
        self.x = 1

def touch(n, a: C, b: C) -> int:
    a.x = 2
    return b.x

def make() -> int:
    a = C()
    b = C()
    return touch(None, a, b)

print(make())
"""
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "none_parameters.py"
            source.write_text(program)
            original = inspect(source, Path(temporary) / "snapshot")
        touch = next(fn for fn in original["functions"] if fn["symbol"].startswith("@f.touch"))
        self.assertEqual([p["representation"] for p in touch["parameters"]], ["None", "C", "C"])
        results, _ = self.statuses(copy.deepcopy(original))
        self.assertTrue(all(r["status"] == "accepted" for r in results.values()), results)
        for missing, expected in ((0, "accepted"), (1, "rejected")):
            with self.subTest(missing_init=missing):
                snapshot = copy.deepcopy(original)
                make = self.function(snapshot, "@f.make")
                calls = [(block, index) for block in make["blocks"]
                         for index, op in enumerate(block["operations"])
                         if op["op"] == "call" and op["text"] == "@m.C.__init__"]
                self.assertEqual(len(calls), 2)
                block, index = calls[missing]
                del block["operations"][index]
                results, _ = self.statuses(snapshot)
                self.assertEqual(results["@f.make"]["status"], expected, results)

    def test_a_list_store_writes_its_operands_as_escapes(self):
        # (the shared validator's guard model refuses list.store; this model takes a write's
        # operands as escapes, and validates it as the runtime write it stores as: Watch's self
        # stored into log before or after __init__ assigns name, which Watch's lambda reads unflagged)
        def stored(after_name):
            snapshot = self.sample()
            block = self.function(snapshot, "@m.Watch.__init__")["blocks"][0]
            address = next(f"%t{op['results'][0]}" for op in block["operations"] if op["op"] == "field.addr")
            at = next(i for i, op in enumerate(block["operations"])
                      if op["op"] == "mem.store" and op["operands"][0]["value"] == address)
            block["operations"].insert(at + 1 if after_name else 0, instruction("list.store", operands=[
                ("%a1", "list[callable[str]]"), ("0", "int"), ("%a0", "*callable[str]")]))
            return self.statuses(snapshot)[0]["@m.Watch.__init__"]
        self.assertEqual(stored(True)["status"], "accepted")
        result = stored(False)
        self.assertEqual((result["status"], tuple(result["why"]["site"][:3])), ("rejected", ("entry", 0, "escapes")),
                         result)

    def test_a_type_past_the_validators_bound_is_validated_by_its_short_name(self):
        # (such as a constant table's tuple type: the model reads the IR's own types)
        snapshot = self.sample()
        watch = self.function(snapshot, "@m.Watch.__init__")
        long = json.dumps(watch).replace("callable[str]", "callable[" + "tuple[str," * 30 + "str" + "]" * 30 + "]")
        watch.clear()
        watch.update(json.loads(long))
        self.assertGreater(max(len(op["type"]) for block in watch["blocks"] for op in block["operations"]), 256)
        self.assertEqual(self.statuses(snapshot)[0]["@m.Watch.__init__"]["status"], "accepted")

    def test_forms_beyond_the_model_are_refused(self):
        snapshot = self.sample()
        del snapshot["class_layouts"]
        with self.assertRaisesRegex(ValueError, "missing class_layouts"):
            fields.check_all(snapshot, CHECKER)
        snapshot = self.sample()
        either = self.function(snapshot, "@f.either")
        block = next(b for b in either["blocks"] if any(op["op"] == "alloc.fixed" for op in b["operations"]))
        offset = next(i for i, op in enumerate(block["operations"]) if op["op"] == "alloc.fixed")
        allocation = f"%t{block['operations'][offset]['results'][0]}"
        block["operations"].insert(offset + 1, {"op": "mach.load", "type": "int", "text": "", "immediate": 2,
                                                "descriptor": "", "results": [9999], "targets": [],
                                                "operands": [{"value": allocation, "type": "%ptr"}]})
        results, _ = self.statuses(snapshot)
        self.assertEqual(results["@f.either"]["status"], "unsupported")
        self.assertIn("raw read", results["@f.either"]["why"])


BOUND = """from typing import Callable, ClassVar


def one() -> int:
    return 1


def pick() -> Callable[[], int]:
    return one


def make(n: int) -> Callable[[], int]:
    def inner(o: object = None) -> int:
        return n if o is None else n + 1

    return inner


class Pair:
    n: int = 7
    left: ClassVar[Callable[[], int]] = pick()
    made: ClassVar[Callable[[], int]] = make(3)
    right: ClassVar[Callable[[], int]] = lambda p=None: 2 if p is None else p.n


def build() -> Pair:
    made = Pair()
    return made


p = Pair()
q = build()
print(Pair.left(), p.made(), p.right(), q.right())
q.right = Pair.right
print(q.right())
"""


class BoundCallableTests(unittest.TestCase):
    """A function read through an object, which a class attribute holds, is bound to each object
    as it is made: a Callable whose environment holds the object (a capture), stored into the
    object's own field before its other fields. In build(), Pair's left and made are bound by a
    call of a binder (dyn.callback.bind, whose last path makes a closure's tuple), right by a
    Callable build() makes. Each control mutates that compiled IR."""

    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for field initialization controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "bound.py"
            source.write_text(BOUND)
            cls.snapshot = inspect(source, Path(temporary) / "snapshot")
        cls.fields = cls.snapshot["class_layouts"]["Pair"]["fields"]

    def sample(self):
        """A copy of the snapshot, build()'s block that makes the Pair, its operations and the Pair."""
        snapshot = copy.deepcopy(self.snapshot)
        build = FieldInitTests.function(snapshot, "@f.build")
        block = next(b for b in build["blocks"] if any(op["op"] == "alloc.fixed" for op in b["operations"]))
        ops = block["operations"]
        obj = next(f"%t{op['results'][0]}" for op in ops if op["op"] == "alloc.fixed" and op["type"] == "Pair")
        return snapshot, ops, obj

    def binds(self, ops, obj):
        """The offsets of build()'s binder calls, given the Pair."""
        return [i for i, op in enumerate(ops) if op["op"] == "call" and op["text"].startswith("@dyn.callback.bind.")
                and op["operands"][0]["value"] == obj]

    @staticmethod
    def stored(ops, value):
        """The offset of the field store of value."""
        return next(i for i, op in enumerate(ops) if op["op"] == "mem.store" and op["operands"][1]["value"] == value)

    def status(self, snapshot, symbol="@f.build"):
        return FieldInitTests.statuses(snapshot)[0][symbol]

    def field_load(self, obj, name, result):
        address = instruction("field.addr", "&callable[int]", results=[result], operands=[(obj, "Pair")])
        address["immediate"] = self.fields.index(name)
        return [address, instruction("mem.load", "callable[int]", results=[result + 1],
                                     operands=[(f"%t{result}", "&callable[int]")])]

    @staticmethod
    def binder(snapshot, ops, obj):
        """The binder build()'s first binder call calls."""
        return FieldInitTests.function(snapshot, next(op["text"] for op in ops if op["op"] == "call"
                                                      and op["text"].startswith("@dyn.callback.bind.")))

    def binder_leaks_object(self, snapshot, ops, obj):  # the binder also stores its object into a global
        entry = self.binder(snapshot, ops, obj)["blocks"][0]["operations"]
        load = next(i for i, op in enumerate(entry) if op["op"] == "mem.load" and op["type"] == "Pair")
        entry.insert(load + 1, instruction("mach.store", operands=[
            ("@g.leaked", "%ptr"), (f"%t{entry[load]['results'][0]}", "%ptr")]))
        return self.binds(ops, obj)[0], "escapes"

    def binder_keeps_callable(self, snapshot, ops, obj):  # the binder also stores the Callable it returns
        for block in self.binder(snapshot, ops, obj)["blocks"]:
            last = block["operations"][-1]
            made = [op for op in block["operations"] if op["op"] == "rt" and op["text"] == "alloc"]
            if last["op"] == "ret" and made and last["operands"][0]["value"] == f"%t{made[0]['results'][0]}":
                block["operations"].insert(-1, instruction("mach.store", operands=[
                    ("@g.leaked", "%ptr"), (last["operands"][0]["value"], "%ptr")]))
                return self.binds(ops, obj)[0], "escapes"
        raise AssertionError("no Callable the binder returns")

    def binder_keeps_tuple(self, snapshot, ops, obj):  # the binder also stores the tuple that holds its object
        for block in self.binder(snapshot, ops, obj)["blocks"]:
            made = [f"%t{op['results'][0]}" for op in block["operations"] if op["op"] == "alloc.fixed"]
            if made:
                block["operations"].insert(-1, instruction("mach.store", operands=[("@g.leaked", "%ptr"),
                                                                                   (made[0], "%ptr")]))
                return self.binds(ops, obj)[0], "escapes"
        raise AssertionError("no tuple the binder makes")

    def test_bound_callables_prove_construction(self):
        snapshot, ops, obj = self.sample()
        results, contracts = FieldInitTests.statuses(snapshot)
        self.assertEqual({name for name, r in results.items() if r["status"] != "accepted"}, set(), results)
        self.assertEqual(len(self.binds(ops, obj)), 2)
        self.assertTrue(any(op["op"] == "rt" and op["text"] == "alloc" for op in ops))
        binder = ops[self.binds(ops, obj)[0]]["text"]
        self.assertIn(binder, fields.Context(snapshot).binders)
        # (the binder is given no object under construction: its call makes a capture of it)
        self.assertNotIn(binder, results)
        self.assertFalse(any(symbol == binder for symbol, _ in contracts))
        self.assertGreater(results["@f.build"]["counts"]["escapes"], 0)

    def test_controls_are_rejected(self):
        def read_before_store(snapshot, ops, obj):  # made, read after the binder call, before its store
            at = self.binds(ops, obj)[0]
            ops[at + 1:at + 1] = self.field_load(obj, "made", 9001)
            return at + 2, "reads"

        def capture_read_early(snapshot, ops, obj):  # the capture loaded back from left, as made is unset
            at = self.stored(ops, f"%t{ops[self.binds(ops, obj)[0]]['results'][0]}")
            ops[at + 1:at + 1] = self.field_load(obj, "left", 9001)
            return at + 2, "escapes"

        def capture_to_call(snapshot, ops, obj):  # the capture given to a call before its object is complete
            at = self.binds(ops, obj)[0]
            ops.insert(at + 1, instruction("call", "None", "@f.elsewhere",
                                           operands=[(f"%t{ops[at]['results'][0]}", "callable[int]")]))
            return at + 1, "escapes"

        def capture_to_global(snapshot, ops, obj):
            at = self.binds(ops, obj)[0]
            ops.insert(at + 1, instruction("mach.store", operands=[("@g.leaked", "%ptr"),
                                                                   (f"%t{ops[at]['results'][0]}", "%ptr")]))
            return at + 1, "escapes"

        def capture_returned(snapshot, ops, obj):
            at = self.binds(ops, obj)[0]
            del ops[at + 1:]
            ops.append(instruction("ret", operands=[(f"%t{ops[at]['results'][0]}", "callable[int]")]))
            return at + 1, "escapes"

        def made_capture_to_global(snapshot, ops, obj):  # the Callable build() makes, stored where other code reads it
            made = next(f"%t{op['results'][0]}" for op in ops if op["op"] == "rt" and op["text"] == "alloc")
            at = self.stored(ops, made)
            ops.insert(at, instruction("mach.store", operands=[("@g.leaked", "%ptr"), (made, "%ptr")]))
            return at, "escapes"

        def capture_into_other_object(snapshot, ops, obj):  # left's capture also held by another Pair, which escapes
            capture = f"%t{ops[self.binds(ops, obj)[0]]['results'][0]}"
            at = self.stored(ops, capture)
            other = [instruction("alloc.fixed", "Pair", results=[9001])]
            for k, name in enumerate(self.fields):
                address = instruction("field.addr", "&int" if name == "n" else "&callable[int]", results=[9002 + k],
                                      operands=[("%t9001", "Pair")])
                address["immediate"] = k
                held = ("0", "int") if name == "n" else (capture, "callable[int]") if name == "left" else (
                    "null", "callable[int]")
                other += [address, instruction("mem.store", operands=[(f"%t{9002 + k}", address["type"]), held])]
            other.append(instruction("mach.store", operands=[("@g.leaked", "%ptr"), ("%t9001", "%ptr")]))
            ops[at + 1:at + 1] = other
            return at + 1 + other.index(next(op for op in other if op["op"] == "mem.store"
                                             and op["operands"][1]["value"] == capture)), "escapes"

        def made_escapes_unfilled(snapshot, ops, obj):  # right's Callable stored to a global before it holds the Pair
            made = next(f"%t{op['results'][0]}" for op in ops if op["op"] == "rt" and op["text"] == "alloc")
            environment = next(i for i, op in enumerate(ops) if op["op"] == "mach.store"
                               and op["operands"][1]["value"] == obj)
            ops.insert(environment, instruction("mach.store", operands=[("@g.leaked", "%ptr"), (made, "%ptr")]))
            return environment + 1, "escapes"

        def init_given_capture(snapshot, ops, obj):  # __init__ given the Pair while left holds its capture
            at = self.stored(ops, f"%t{ops[self.binds(ops, obj)[0]]['results'][0]}")
            call = next(i for i, op in enumerate(ops) if op["op"] == "call" and op["text"] == "@m.Pair.__init__")
            ops.insert(at + 1, ops.pop(call))
            return at + 1, "escapes"

        for control in (read_before_store, capture_read_early, capture_to_call, capture_to_global, capture_returned,
                        made_capture_to_global, capture_into_other_object, made_escapes_unfilled,
                        init_given_capture, self.binder_leaks_object, self.binder_keeps_callable,
                        self.binder_keeps_tuple):
            with self.subTest(control=control.__name__):
                snapshot, ops, obj = self.sample()
                offset, kind = control(snapshot, ops, obj)
                result = self.status(snapshot)
                self.assertEqual(result["status"], "rejected", result)
                # (by the obligation the control breaks, where it breaks it)
                self.assertEqual(tuple(result["why"]["site"][1:3]), (offset, kind), result)

    def test_controls_need_the_binder_check(self):
        # (were any function a binder, each that also stores its object, Callable or tuple into a
        # global would be followed as a capture, and build() accepted)
        original = fields.binder_functions
        for control in (self.binder_leaks_object, self.binder_keeps_callable, self.binder_keeps_tuple):
            with self.subTest(control=control.__name__):
                snapshot, ops, obj = self.sample()
                control(snapshot, ops, obj)
                fields.binder_functions = lambda functions: set(functions)
                try:
                    weakened = self.status(copy.deepcopy(snapshot))
                finally:
                    fields.binder_functions = original
                self.assertEqual(weakened["status"], "accepted", weakened)
                self.assertEqual(self.status(snapshot)["status"], "rejected")

if __name__ == "__main__":
    unittest.main()
