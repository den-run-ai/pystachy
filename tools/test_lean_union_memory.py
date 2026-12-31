"""Union reads of typed union memory: each write proved in its union, each read assuming it.

Each refutation corrupts actual compiler IR of examples/union_memory.py or union_defaults.py, or of
small programs (PROGRAMS) compiled in the test's temporary directory: a write outside its union (a
field, a packed container item, a parameter, an indirect call's argument), a definition order that
lets a read precede the store it relies on, or a lost initialization. Lean must then reject the read
that assumed the write, while the original program stays proved.
"""
import copy
import os
from pathlib import Path
import tempfile
import unittest

import check_lean_boundary as boundary
import check_lean_guards as guards
from test_lean_union_effects import inspect

ROOT = Path(__file__).resolve().parent.parent
CHECKER = boundary.DEFAULT_CHECKER
EXAMPLES = ROOT / "tools/lean_boundary/examples"
UNION = "union[int,str]"
# Programs of shapes the examples lack, compiled into the test's temporary directory: a Callable
# called through its constant (apply calls measure through @cv.0, which only @cvo.0 names), a
# function that runs only as a Callable (show, read after latest's store), the same run inside a
# try before that store (show then has a definition check) and a definition flag (setup runs user
# code before latest's store); fields that "is assigned" flags guard (size reads Box.v after its
# flag's test, show selects Ref.shared or the class default by the flag) and locals that a
# definition flag guards (pick's v, pair's split optional value); boolean joins (both's chained
# isinstance tests through a block that only passes its phi on, optional_member's not, refine's
# or of a phi with a None test, inside's test under a with's handler); a global reloaded after its
# None test (show) and a tuple's None item read at a variable index (item); a dict written through
# an optional local (build's current), whose values show reads.
PROGRAMS = {
    "indirect": '''from typing import Callable


def measure(value: int | str) -> int:
    if isinstance(value, int):
        return value
    return len(value)


def apply(f: Callable[[int | str], int], v: int | str) -> int:
    return f(v)


print(apply(measure, 3), apply(measure, "abc"))
''',
    "late": '''from typing import Callable


def show() -> int:
    v = latest
    if isinstance(v, int):
        return v
    return len(v)


def run(f: Callable[[], int]) -> int:
    return f()


latest: int | str = "abc"
print(run(show))
''',
    "early": '''from typing import Callable


def show() -> int:
    v = latest
    if isinstance(v, int):
        return v
    return len(v)


def run(f: Callable[[], int]) -> int:
    return f()


try:
    print(run(show))
except NameError:
    print("not yet")
latest: int | str = "abc"
print(run(show))
''',
    "lookup": '''def describe(table: dict[str, int | str], key: str) -> int:
    v = table.get(key)
    if v is None:
        return -1
    if isinstance(v, int):
        return v
    return len(v)


print(describe({"a": 1, "b": "xyz"}, "a"), describe({"a": 1, "b": "xyz"}, "b"), describe({}, "c"))
''',
    "fields": '''class Box:
    def setup(self, v: int | str) -> None:
        self.v = v

    def size(self) -> int:
        v = self.v
        if isinstance(v, int):
            return v
        return len(v)


class Ref:
    shared: int | str = 1

    def own(self) -> None:
        self.shared = "own"


def show(r: Ref) -> str:
    v = r.shared
    if isinstance(v, int):
        return str(v + 1)
    return v


b = Box()
b.setup(3)
print(b.size())
b.setup("abc")
print(b.size())
first, second = Ref(), Ref()
second.own()
print(show(first), show(second))
Ref.shared = 5
print(show(first), show(second))
''',
    "joins": '''class Base:
    def __init__(self, n: int) -> None:
        self.n = n


class Quiet:
    def __enter__(self) -> None:
        return None

    def __exit__(self, kind, value, trace) -> bool:
        return False


def both(x: Base | int, y: Base | int) -> int:
    if isinstance(x, Base) and isinstance(y, Base):
        return x.n + y.n
    return 0


def optional_member(value: int | str | None) -> str:
    if not isinstance(value, str):
        if value is None:
            return "none"
        return str(value + 1)
    return value.upper()


def refine(x: int | str | bool | float | None) -> str:
    if isinstance(x, (int, str)) and not isinstance(x, (str, bool)):
        return str(x + 1)
    if not isinstance(x, (int, str, type(None))):
        return str(x + 0.5)
    return "other"


def inside(v: Base | int | None) -> int:
    with Quiet():
        if isinstance(v, Base):
            return v.n
    return 0


print(both(Base(1), Base(2)), both(Base(1), 3), both(4, Base(5)))
print(optional_member(3), optional_member("ab"), optional_member(None))
print(refine(1), refine(1.5), refine(True), refine("word"), refine(None))
print(inside(Base(8)), inside(9), inside(None))
''',
    "globals": '''class A:
    def __init__(self) -> None:
        self.a = 1


class B:
    def __init__(self) -> None:
        self.b = "x"


found: A | B | None = None


def remember(v: A | B | None) -> None:
    global found
    found = v


def show() -> str:
    if found is None:
        return "none"
    return str(vars(found))


def item(i: int) -> str:
    t = (1, "a", None, [2])
    v = t[i]
    if v is None:
        return "none"
    return str(v)


print(show())
remember(A())
print(show())
remember(B())
print(show())
print(item(0), item(1), item(2), item(3))
''',
    "optional_receiver": '''def build(keys: list[str]) -> dict[str, int | str]:
    current: dict[str, int | str] | None = None
    out: dict[str, int | str] = {}
    for k in keys:
        if current is None:
            current = out
        current[k] = len(k)
        current[k + "!"] = k
    return out


def show(d: dict[str, int | str]) -> str:
    text = ""
    for v in d.values():
        if isinstance(v, int):
            text += str(v + 1)
        else:
            text += v
    return text


print(show(build(["ab", "c"])))
''',
    "locals": '''def pick(flag: bool, n: int) -> str:
    if flag:
        v: int | str = n
    if flag:
        if isinstance(v, int):
            return str(v + 1)
        return v
    return ""


def pair(initialize: bool, take: bool, x: int) -> int:
    if initialize:
        value = None
        if take:
            value = x
    return 17 if value is None else value


print(pick(True, 4), pick(False, 4), pair(True, True, 2), pair(True, False, 2))
''',
    "flagged": '''def show() -> int:
    v = latest
    if isinstance(v, int):
        return v
    return len(v)


def setup() -> None:
    print("setup")


setup()
latest: int | str = "abc"
print(show())
''',
}


class UnionMemoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not CHECKER.is_file():
            if os.environ.get("LEAN_BOUNDARY_REQUIRED") == "1":
                raise RuntimeError("Lean checker required for union memory controls")
            raise unittest.SkipTest("build the Lean boundary checker")
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.memory = inspect(EXAMPLES / "union_memory.py", Path(cls.temp.name) / "memory")
        cls.defaults = inspect(EXAMPLES / "union_defaults.py", Path(cls.temp.name) / "defaults")
        for name, text in PROGRAMS.items():
            source = Path(cls.temp.name) / f"{name}.py"
            source.write_text(text)
            setattr(cls, name, inspect(source, Path(cls.temp.name) / name))

    @staticmethod
    def function(snapshot, symbol):
        return next(fn for fn in snapshot["functions"] if fn["symbol"] == symbol)

    @staticmethod
    def operations(fn):
        return [(block, offset, op) for block in fn["blocks"] for offset, op in enumerate(block["operations"])]

    def status(self, snapshot, symbol):
        report, _ = guards.check_all(snapshot, CHECKER)
        return next(r["status"] for r in report["records"] if r["function"] == symbol
                    and r.get("scope") != guards.REMOVALS)

    def test_examples_prove_every_read(self):
        for snapshot in (self.memory, self.defaults):
            report, code = guards.check_all(copy.deepcopy(snapshot), CHECKER)
            self.assertEqual(code, 0, [r for r in report["records"] if r["status"] != "accepted"])
            self.assertEqual(report["proved_union_reads"], report["union_reads"])
            self.assertGreaterEqual(report["union_reads"], 12)

    def test_field_store_outside_its_union_is_rejected(self):
        snapshot = copy.deepcopy(self.memory)
        init = self.function(snapshot, "@m.Reading.__init__")
        store = next(op for _, _, op in self.operations(init) if op["op"] == "mem.store"
                     and op["operands"][0]["type"] == "&" + UNION and op["operands"][0]["value"].startswith("%t"))
        store["operands"][1] = {"value": "null", "type": UNION}
        self.assertEqual(self.status(snapshot, "@m.Reading.size"), "rejected")

    def test_uninitialized_field_is_rejected(self):
        # (the field checker rejects __init__: the class's field may be unassigned where read)
        snapshot = copy.deepcopy(self.memory)
        init = self.function(snapshot, "@m.Reading.__init__")
        for block in init["blocks"]:
            block["operations"] = [op for op in block["operations"] if not (
                op["op"] == "mem.store" and op["operands"][0]["value"].startswith("%t"))]
        self.assertEqual(self.status(snapshot, "@m.Reading.size"), "rejected")

    def test_packed_item_outside_its_union_is_rejected(self):
        snapshot = copy.deepcopy(self.memory)
        main = self.function(snapshot, "@main.init")
        pack = next(op for _, _, op in self.operations(main) if op["op"] == "slot.pack"
                    and op["operands"][0]["type"] == UNION)
        pack["operands"][0] = {"value": "null", "type": UNION}
        self.assertEqual(self.status(snapshot, "@f.total"), "rejected")
        self.assertEqual(self.status(snapshot, "@f.unpacked"), "rejected")

    def test_argument_outside_its_union_is_rejected(self):
        snapshot = copy.deepcopy(self.memory)
        main = self.function(snapshot, "@main.init")
        call = next(op for _, _, op in self.operations(main) if op["op"] == "call" and op["text"] == "@f.replaced")
        call["operands"][0] = {"value": "null", "type": UNION}
        self.assertEqual(self.status(snapshot, "@f.replaced"), "rejected")

    def test_argument_after_none_parameter_outside_its_union_is_rejected(self):
        # (a None parameter takes no operand: the union argument is the call's first operand)
        snapshot = copy.deepcopy(self.memory)
        noted = next(fn for fn in snapshot["functions"] if fn["symbol"].startswith("@f.noted"))
        self.assertEqual([p["representation"] for p in noted["parameters"]], ["None", UNION])
        main = self.function(snapshot, "@main.init")
        call = next(op for _, _, op in self.operations(main) if op["op"] == "call" and op["text"] == noted["symbol"])
        self.assertEqual(len(call["operands"]), 1)
        call["operands"][0] = {"value": "null", "type": UNION}
        self.assertEqual(self.status(snapshot, noted["symbol"]), "rejected")

    def test_chained_join_branch_swap_is_rejected(self):
        snapshot = copy.deepcopy(self.memory)
        single = self.function(snapshot, "@f.single")
        joins = [block for block in single["blocks"] if [op["op"] for op in block["operations"]] == ["phi", "cbr"]]
        self.assertGreaterEqual(len(joins), 2)
        branch = joins[1]["operations"][1]
        branch["targets"] = branch["targets"][::-1]
        self.assertEqual(self.status(snapshot, "@f.single"), "rejected")

    def test_default_read_before_its_definition_is_rejected(self):
        snapshot = copy.deepcopy(self.defaults)
        self.assertEqual(self.status(copy.deepcopy(snapshot), "@m.Span.grown"), "accepted")
        main = self.function(snapshot, "@main.init")
        entry = main["blocks"][0]["operations"]
        call = next(op for block in main["blocks"] for op in block["operations"]
                    if op["op"] == "call" and op["text"] == "@f.make")
        # (make, which reads Span's defaults, called before the class statement stores them)
        early = copy.deepcopy(call)
        early["results"] = [max(n for fn in snapshot["functions"] for _, _, op in self.operations(fn)
                                for n in op["results"]) + 1]
        entry.insert(0, early)
        self.assertEqual(self.status(snapshot, "@m.Span.grown"), "rejected")

    def test_list_item_that_is_no_box_of_its_union_is_rejected(self):
        # (the str's raw word, not its box, appended to the list[int | str] that total unpacks)
        snapshot = copy.deepcopy(self.memory)
        main = self.function(snapshot, "@main.init")
        producers = {f"%t{n}": op for _, _, op in self.operations(main) for n in op["results"]}
        append = [op for _, _, op in self.operations(main) if op["op"] == "rt" and op["text"] == "list.append"
                  and op["operands"][0]["type"] == f"list[{UNION}]"][1]
        box = producers[producers[append["operands"][1]["value"]]["operands"][0]["value"]]
        self.assertEqual((box["op"], box["text"], box["operands"][0]["value"]), ("rt", "ubox", "2"))
        append["operands"][1] = {"value": box["operands"][1]["value"], "type": "*" + UNION}
        self.assertEqual(self.status(snapshot, "@f.total"), "rejected")

    def test_a_default_is_a_word_of_the_union_its_result_is_read_as(self):
        # describe's dict.get returns its default, null, where the key is missing: a word of the
        # optional union its result is read as, which its None test excludes. Read as the plain union,
        # without the test, null is no member: the default is checked at the result's type.
        self.assertEqual(self.status(copy.deepcopy(self.lookup), "@f.describe"), "accepted")
        snapshot = copy.deepcopy(self.lookup)
        describe = self.function(snapshot, "@f.describe")
        producers = {f"%t{n}": op for _, _, op in self.operations(describe) for n in op["results"]}
        get = next(op for _, _, op in self.operations(describe) if op["op"] == "rt" and op["text"] == "dict.get")
        self.assertEqual(get["operands"][2]["value"], "0")
        unpack = next(op for _, _, op in self.operations(describe) if op["op"] == "slot.unpack"
                      and op["operands"][0]["value"] == f"%t{get['results'][0]}")
        get["type"], unpack["type"], unpack["operands"][0]["type"] = "*" + UNION, UNION, "*" + UNION
        tested = next(block for block, _, op in self.operations(describe) if op["op"] == "cbr"
                      and producers[op["operands"][0]["value"]]["op"] == "ptr.cmp")
        tested["operations"][-1] = {"op": "br", "type": "", "text": "", "immediate": 0, "descriptor": "",
                                    "results": [], "operands": [], "targets": [tested["operations"][-1]["targets"][1]]}
        self.assertEqual(self.status(snapshot, "@f.describe"), "rejected")

    def test_indirect_argument_outside_its_callable_parameter_is_rejected(self):
        # apply calls measure through the adapter @cv.0, whose address only the constant @cvo.0
        # takes. Each argument is obliged in its Callable's parameter union, whatever its own
        # annotation, and a call of no Callable value proves no indirect argument.
        self.assertEqual(self.status(copy.deepcopy(self.indirect), "@f.measure"), "accepted")
        self.assertIn("@cv.0", guards.memory_keys(copy.deepcopy(self.indirect))[2])
        for case in ("null", "unboxed int", "no Callable"):
            with self.subTest(case=case):
                snapshot = copy.deepcopy(self.indirect)
                icall = next(op for _, _, op in self.operations(self.function(snapshot, "@f.apply"))
                             if op["op"] == "icall")
                if case == "null":
                    icall["operands"][2] = {"value": "null", "type": UNION}
                elif case == "unboxed int":
                    icall["operands"][2] = {"value": "3", "type": "int"}
                else:
                    producers = {f"%t{n}": op for _, _, op in self.operations(self.function(snapshot, "@f.apply"))
                                 for n in op["results"]}
                    code = producers[icall["operands"][0]["value"]]
                    icall["operands"][0] = dict(code["operands"][0])  # (the Callable itself, not its code word)
                self.assertEqual(self.status(snapshot, "@f.measure"), "rejected")

    def test_late_functions_follow_main_init_order(self):
        late = guards.late_functions(self.defaults)
        word = "@d.m.Span.grown.by"
        self.assertIn("@f.make", late[word])
        self.assertNotIn("@main.init", late[word])


    def test_late_functions_include_what_an_indirect_call_reaches(self):
        # (run(show) moved before latest's store: show runs only as the Callable @cvo.0 names, and
        # it reads latest without a definition check)
        self.assertEqual(self.status(copy.deepcopy(self.late), "@f.show"), "accepted")
        snapshot = copy.deepcopy(self.late)
        entry = self.function(snapshot, "@main.init")["blocks"][0]["operations"]
        call = entry.pop(next(i for i, op in enumerate(entry) if op["op"] == "call" and op["text"] == "@f.run"))
        store = next(i for i, op in enumerate(entry) if op["op"] == "mem.store" and op["operands"][0]["value"] == "@g.latest")
        entry.insert(store, call)
        self.assertNotIn("@f.show", guards.late_functions(copy.deepcopy(snapshot))["@g.latest"])
        self.assertEqual(self.status(snapshot, "@f.show"), "rejected")

    def test_a_callable_run_before_a_definition_needs_its_definition_check(self):
        # (compiled code: run(show) inside a try before latest's store. show is not late, so only its
        # NameError check proves latest assigned where it reads it)
        self.assertNotIn("@f.show", guards.late_functions(copy.deepcopy(self.early))["@g.latest"])
        self.assertEqual(self.status(copy.deepcopy(self.early), "@f.show"), "accepted")
        snapshot = copy.deepcopy(self.early)
        check = next(op for _, _, op in self.operations(self.function(snapshot, "@f.show"))
                     if op["op"] == "check" and op["text"].startswith("NameError"))
        check["operands"][0] = {"value": "false", "type": "bool"}
        self.assertEqual(self.status(snapshot, "@f.show"), "rejected")

    def test_definition_flag_set_through_another_address_is_no_witness(self):
        # (the flag set through a mach.addr of it, then show called before latest's store: a flag
        # whose address is used but to load or store it whole is no definition flag)
        self.assertEqual(guards.def_flags(copy.deepcopy(self.flagged)), {"@g.latest.def": frozenset({"@g.latest"})})
        self.assertEqual(self.status(copy.deepcopy(self.flagged), "@f.show"), "accepted")
        snapshot = copy.deepcopy(self.flagged)
        entry = self.function(snapshot, "@main.init")["blocks"][0]["operations"]
        call = copy.deepcopy(next(op for op in entry if op["op"] == "call" and op["text"] == "@f.show"))
        number = max(n for fn in snapshot["functions"] for _, _, op in self.operations(fn) for n in op["results"]) + 1
        call["results"] = [number]
        address = dict(copy.deepcopy(call), op="mach.addr", type="%ptr", text="int", results=[number + 1],
                       operands=[{"value": "@g.latest.def", "type": "%ptr"}, {"value": "0", "type": "int"}])
        store = dict(copy.deepcopy(call), op="mach.store", type="", text="", results=[],
                     operands=[{"value": f"%t{number + 1}", "type": "%ptr"}, {"value": "true", "type": "bool"}])
        entry[1:1] = [address, store, call]
        self.assertNotIn("@g.latest.def", guards.def_flags(copy.deepcopy(snapshot)))
        self.assertEqual(self.status(snapshot, "@f.show"), "rejected")

    def flagged_read(self, snapshot):
        """Box.size's flag load, its test and its field's load (after the test, in another block)."""
        size = self.function(snapshot, "@m.Box.size")
        producers = {f"%t{n}": op for _, _, op in self.operations(size) for n in op["results"]}
        check = next(op for _, _, op in self.operations(size) if op["op"] == "check" and op["text"].startswith("AttributeError"))
        flag = producers[check["operands"][0]["value"]]["operands"][0]["value"]
        read = next((block, offset) for block, offset, op in self.operations(size) if op["op"] == "mem.load"
                    and op["type"] == UNION and producers[op["operands"][0]["value"]]["op"] == "field.addr")
        return size, producers, check, flag, read

    def test_a_field_read_after_its_flag_test_is_assigned(self):
        for symbol in ("@m.Box.size", "@f.show"):
            self.assertEqual(self.status(copy.deepcopy(self.fields), symbol), "accepted")
        # (each store of true in Box's and Ref's flags follows a store of their field: field_flags)
        self.assertEqual(set(guards.field_flags(copy.deepcopy(self.fields)).values()), {("Box", 0), ("Ref", 0)})
        for case in ("removed", "swapped"):
            with self.subTest(case=case):
                snapshot = copy.deepcopy(self.fields)
                _, _, check, flag, _ = self.flagged_read(snapshot)
                # (the read then also runs where the flag is false, or only there)
                check["operands"][0] = {"value": "false" if case == "removed" else flag, "type": "bool"}
                self.assertEqual(self.status(snapshot, "@m.Box.size"), "rejected")
        snapshot = copy.deepcopy(self.fields)
        select = next(op for _, _, op in self.operations(self.function(snapshot, "@f.show")) if op["op"] == "select")
        select["operands"][1:] = select["operands"][:0:-1]  # (the field where its flag is false)
        self.assertEqual(self.status(snapshot, "@f.show"), "rejected")

    def test_a_flag_set_without_its_field_first_tells_nothing(self):
        # (Box.setup's flag set before its field's store, or with no store of it, or a new Box's
        # flag set through a raw address of it, which a flag's store need not show)
        self.assertEqual(self.status(copy.deepcopy(self.fields), "@m.Box.size"), "accepted")
        for case in ("flag first", "no field", "raw address"):
            with self.subTest(case=case):
                snapshot = copy.deepcopy(self.fields)
                entry = self.function(snapshot, "@m.Box.setup")["blocks"][0]["operations"]
                field = next(i for i, op in enumerate(entry) if op["op"] == "mem.store" and op["operands"][0]["type"] == "&" + UNION
                             and op["operands"][0]["value"].startswith("%t"))
                if case == "flag first":
                    stored = entry.pop(field)
                    flag = next(i for i, op in enumerate(entry) if op["op"] == "mem.store" and op["operands"][1]["value"] == "true")
                    entry.insert(flag + 1, stored)
                elif case == "no field":
                    entry.pop(field)
                else:
                    main = self.function(snapshot, "@main.init")
                    block, offset, made = next((block, offset, op) for block, offset, op in self.operations(main)
                                               if op["op"] == "alloc.fixed" and op["type"] == "Box")
                    number = max(n for fn in snapshot["functions"] for _, _, op in self.operations(fn) for n in op["results"]) + 1
                    address = dict(copy.deepcopy(made), op="mach.addr", type="%ptr", text="int", results=[number],
                                   operands=[{"value": f"%t{made['results'][0]}", "type": "%ptr"}, {"value": "1", "type": "int"}])
                    store = dict(copy.deepcopy(made), op="mach.store", type="", results=[],
                                 operands=[{"value": f"%t{number}", "type": "%ptr"}, {"value": "true", "type": "bool"}])
                    block["operations"][offset + 1:offset + 1] = [address, store]
                self.assertNotIn(("Box", 0), set(guards.field_flags(copy.deepcopy(snapshot)).values()))
                self.assertEqual(self.status(snapshot, "@m.Box.size"), "rejected")

    def test_a_field_written_between_its_flag_test_and_its_read_is_not_assumed(self):
        # (null stored into Box.v after its flag's test, before its read)
        self.assertEqual(self.status(copy.deepcopy(self.fields), "@m.Box.size"), "accepted")
        snapshot = copy.deepcopy(self.fields)
        size, producers, _, _, (block, offset) = self.flagged_read(snapshot)
        address = block["operations"][offset]["operands"][0]
        block["operations"].insert(offset, {"op": "mem.store", "type": "", "text": "", "immediate": 0, "descriptor": "",
                                            "results": [], "operands": [dict(address), {"value": "null", "type": UNION}],
                                            "targets": [], "location": block["operations"][offset]["location"]})
        self.assertEqual(self.status(snapshot, "@m.Box.size"), "rejected")

    def test_a_local_read_needs_its_definition_check(self):
        # (pick's v and pair's split value are bound only where their definition flags are set)
        for symbol in ("@f.pick", "@f.pair"):
            self.assertEqual(self.status(copy.deepcopy(self.locals), symbol), "accepted")
            for case in ("removed", "swapped"):
                with self.subTest(symbol=symbol, case=case):
                    snapshot = copy.deepcopy(self.locals)
                    fn = self.function(snapshot, symbol)
                    producers = {f"%t{n}": op for _, _, op in self.operations(fn) for n in op["results"]}
                    for _, _, op in self.operations(fn):
                        if op["op"] == "check" and op["text"].startswith("UnboundLocalError"):
                            flag = producers[op["operands"][0]["value"]]["operands"][0]["value"]
                            op["operands"][0] = {"value": "false" if case == "removed" else flag, "type": "bool"}
                    self.assertEqual(self.status(snapshot, symbol), "rejected")

    def test_a_definition_flag_set_before_its_local_tells_nothing(self):
        # (v's flag set true before v's store: v may be unbound where the flag is set)
        self.assertEqual(self.status(copy.deepcopy(self.locals), "@f.pick"), "accepted")
        snapshot = copy.deepcopy(self.locals)
        pick = self.function(snapshot, "@f.pick")
        number = next(op["results"][0] for op in pick["slots"] if op["immediate"] == 1)
        flag, local = f"%v.def.{number}", f"%v.{number}"
        self.assertIn(local, guards.local_flags(copy.deepcopy(pick))[flag])
        ops = next(block for block, _, op in self.operations(pick) if op["op"] == "mem.store"
                   and op["operands"][0]["value"] == flag)["operations"]
        position = next(i for i, op in enumerate(ops) if op["op"] == "mem.store" and op["operands"][0]["value"] == flag)
        self.assertEqual(ops[position - 1]["operands"][0]["value"], local)
        ops.insert(position - 1, ops.pop(position))
        self.assertNotIn(local, guards.local_flags(copy.deepcopy(pick)).get(flag, ()))
        self.assertEqual(self.status(snapshot, "@f.pick"), "rejected")

    def join(self, fn, shape):
        """fn's block whose operations are shape (their opcodes), the one join of that form."""
        found = [block for block in fn["blocks"] if [op["op"] for op in block["operations"]] == shape]
        self.assertEqual(len(found), 1, shape)
        return found[0]

    def test_a_threaded_join_keeps_what_each_edge_decided(self):
        symbols = ("@f.both", "@f.optional_member", "@f.refine", "@f.inside")
        for symbol in symbols:
            self.assertEqual(self.status(copy.deepcopy(self.joins), symbol), "accepted")
        def passed(fn):
            # (both's block that only passes the second test's phi on: its value from the tag test,
            # made true, where y may be an int; a None y never reaches a payload read)
            phi = self.join(fn, ["phi", "br"])["operations"][0]
            next(a for a in phi["operands"] if a["value"].startswith("%t"))["value"] = "true"
        def chained(fn):
            # (the last join's value from the first join's edge, where x is not Base, made true)
            block = next(b for b in fn["blocks"] if [op["op"] for op in b["operations"]] == ["phi", "cbr"]
                         and all(a["value"].startswith("%t") for a in b["operations"][0]["operands"]))
            block["operations"][0]["operands"][0]["value"] = "true"
        def swapped(shape):
            def swap(fn):
                branch = self.join(fn, shape)["operations"][-1]
                branch["targets"].reverse()
            return swap
        def anded(fn):
            # (refine's or of the phi and the None test made an and: the float read then also
            # runs for an int, a str and None)
            block = self.join(fn, ["phi", "ptr.cmp", "scalar.bin", "scalar.bin", "cbr"])
            block["operations"][2]["text"] = "and"
        first = next(b for b in self.function(self.joins, "@f.both")["blocks"]
                     if [op["op"] for op in b["operations"]] == ["phi", "cbr"]
                     and any(a["value"] == "false" for a in b["operations"][0]["operands"]))
        def first_swapped(fn):
            next(b for b in fn["blocks"] if b["label"] == first["label"])["operations"][-1]["targets"].reverse()
        cases = [("@f.both", "passed on", passed), ("@f.both", "chained", chained),
                 ("@f.both", "first branch swapped", first_swapped),
                 ("@f.optional_member", "not swapped", swapped(["phi", "scalar.bin", "cbr"])),
                 ("@f.refine", "or made and", anded), ("@f.inside", "handled swapped", swapped(["phi", "cbr"]))]
        for symbol, case, mutate in cases:
            with self.subTest(symbol=symbol, case=case):
                snapshot = copy.deepcopy(self.joins)
                mutate(self.function(snapshot, symbol))
                self.assertEqual(self.status(snapshot, symbol), "rejected")

    def test_a_global_reloaded_after_its_test_keeps_what_it_tested(self):
        # (show reloads found after its None test; item's None arm is a word read as None)
        for symbol in ("@f.show", "@f.item"):
            self.assertEqual(self.status(copy.deepcopy(self.globals), symbol), "accepted")
        def loaded(fn):
            # (show's first load of found, whose None test then tells nothing of found: a write
            # between them must end what the test says of the global)
            return next((block, offset, op) for block, offset, op in self.operations(fn)
                        if op["op"] == "mem.load" and op["operands"][0]["value"] == "@g.found")
        def stored(fn):
            block, offset, load = loaded(fn)
            block["operations"].insert(offset + 1, dict(copy.deepcopy(load), op="mem.store", type="", results=[],
                                                        operands=[dict(load["operands"][0]),
                                                                  {"value": "null", "type": load["type"]}]))
        def called(fn):
            # (a call of remember, which writes found, here with None)
            block, offset, _ = loaded(fn)
            call = copy.deepcopy(next(op for _, _, op in self.operations(self.function(self.globals, "@main.init"))
                                      if op["op"] == "call" and op["text"] == "@f.remember"))
            call["operands"][0]["value"] = "null"
            block["operations"].insert(offset + 1, call)
        def untested(fn):
            next(op for _, _, op in self.operations(fn) if op["op"] == "cbr")["targets"].reverse()
        def unboxed(fn):
            # (item's branch on the None test of its phi swapped: the None arm reaches str())
            phi = next(op for _, _, op in self.operations(fn) if op["op"] == "phi")
            producers = {f"%t{n}": op for _, _, op in self.operations(fn) for n in op["results"]}
            branch = next(op for _, _, op in self.operations(fn) if op["op"] == "cbr"
                          and producers[op["operands"][0]["value"]]["op"] == "ptr.cmp"
                          and phi["type"] == producers[op["operands"][0]["value"]]["operands"][0]["type"])
            branch["targets"].reverse()
        cases = [("@f.show", "null stored", stored), ("@f.show", "global written by a call", called),
                 ("@f.show", "test swapped", untested), ("@f.item", "None test swapped", unboxed)]
        for symbol, case, mutate in cases:
            with self.subTest(symbol=symbol, case=case):
                snapshot = copy.deepcopy(self.globals)
                mutate(self.function(snapshot, symbol))
                self.assertEqual(self.status(snapshot, symbol), "rejected")

    def test_a_bound_methods_receiver_binds_its_containers_items(self):
        # (lib/datetime.py's _wrap_strftime appends strs through a list's bound append, the value
        # of type fn[d:append:list[str]]: its words are the list's items, not of unknown type,
        # which would drop every packed key of the program)
        self.assertEqual(guards.container_items("fn[d:append:list[str]]"), {"T": "str"})
        self.assertEqual(guards.container_items("fn[d:update:opt[dict[str,union[int,str]]]]"),
                         {"K": "str", "V": "union[int,str]"})
        self.assertEqual(guards.container_items("fn[d:append]"), {})

    def test_an_optional_receiver_binds_its_containers_items(self):
        # (build writes out's values through current, an optional local: each word it stores is a
        # value word of the dict's union, as show reads it. The key's raw str word stored as a value
        # is no box of it: before an optional receiver bound its container's items, the write's own
        # str type alone was taken and show's read of that word as a box was accepted)
        for symbol in ("@f.build", "@f.show"):
            self.assertEqual(self.status(copy.deepcopy(self.optional_receiver), symbol), "accepted")
        snapshot = copy.deepcopy(self.optional_receiver)
        store = next(op for _, _, op in self.operations(self.function(snapshot, "@f.build"))
                     if op["op"] == "rt" and op["text"] == "dict.set")
        receiver = next(op for _, _, op in self.operations(self.function(snapshot, "@f.build"))
                        if op["results"] and f"%t{op['results'][0]}" == store["operands"][0]["value"])
        self.assertTrue(receiver["type"].startswith("opt[dict["), receiver["type"])
        store["operands"][2] = dict(store["operands"][1])
        self.assertEqual(self.status(snapshot, "@f.show"), "rejected")

    def test_a_word_stored_into_a_receiver_of_unknown_items_is_of_unknown_type(self):
        # (the same raw str word stored as a value, through a receiver whose items the check cannot
        # read off its type, %ptr or dyn: the dict may be any container, so the word may be read as
        # its union; before, its own str annotation was taken and show's read was accepted)
        for typ in ("%ptr", "dyn"):
            with self.subTest(receiver=typ):
                snapshot = copy.deepcopy(self.optional_receiver)
                operations = [op for _, _, op in self.operations(self.function(snapshot, "@f.build"))]
                store = next(op for op in operations if op["op"] == "rt" and op["text"] == "dict.set")
                receiver = next(op for op in operations
                                if op["results"] and f"%t{op['results'][0]}" == store["operands"][0]["value"])
                receiver["type"] = store["operands"][0]["type"] = typ
                self.assertEqual(self.status(copy.deepcopy(snapshot), "@f.build"), "accepted")
                store["operands"][2] = dict(store["operands"][1])
                self.assertEqual(self.status(snapshot, "@f.show"), "rejected")

    def test_a_closures_union_cell_is_read_in_its_domain(self):
        # (tests/programs/language/closure_call_narrowed.py: union_isinstance's g tests its owner's
        # int | str cell, calls cb, and reads the cell again as the str its test found. Each store
        # into the cell is proved in its union, the owner stores it before it makes g, and only the
        # owner stores it (ownedcells). Corruptions: g loading the cell's pointer from the word of
        # cb's cell, the owner storing null or a raw word into the cell, the owner storing it only
        # after g has run, and a cell ownedcells does not name)
        snapshot = inspect(ROOT / "tests/programs/language/closure_call_narrowed.py", Path(self.temp.name) / "narrowed")
        self.assertEqual(self.status(copy.deepcopy(snapshot), "@c.4.1"), "accepted")
        def found(mutated, symbol, predicate):
            return next(op for _, _, op in self.operations(self.function(mutated, symbol)) if predicate(op))
        def cell_store(op):
            return op["op"] == "mem.store" and op["operands"][0]["type"] == "&" + UNION
        with self.subTest(case="another word"):
            mutated = copy.deepcopy(snapshot)
            found(mutated, "@c.4.1", lambda op: op["op"] == "mach.addr" and op["operands"][1]["value"] == "0")[
                "operands"][1]["value"] = "1"
            self.assertEqual(self.status(mutated, "@c.4.1"), "rejected")
        for value in ("null", "5"):
            with self.subTest(case="stored", value=value):
                mutated = copy.deepcopy(snapshot)
                found(mutated, "@f.union_isinstance", cell_store)["operands"][1] = {"value": value, "type": UNION}
                self.assertEqual(self.status(mutated, "@c.4.1"), "rejected")
        with self.subTest(case="read before the store"):
            mutated = copy.deepcopy(snapshot)
            entry = self.function(mutated, "@f.union_isinstance")["blocks"][0]["operations"]
            store = next(op for op in entry if cell_store(op))
            entry.remove(store)
            call = next(op for op in entry if op["op"] == "call" and op["text"] == "@c.4.1")
            entry.insert(entry.index(call) + 1, store)
            self.assertEqual(self.status(mutated, "@c.4.1"), "rejected")
        with self.subTest(case="not owned"):
            # (were the cell also stored by a nested function, cb's call might store a member
            # other than the str g's test found)
            mutated = copy.deepcopy(snapshot)
            mutated["lowering"]["functions"]["@c.4.1"]["ownedcells"] = []
            self.assertEqual(self.status(mutated, "@c.4.1"), "rejected")

    def test_a_generators_returned_word_is_a_word_of_what_it_returns(self):
        # (tests/programs/generators/gen_value_returned.py: sub_union, a Generator[int, None,
        # int | str], returns boxes of its union, which delegate reads through gen.value and tests;
        # main awaits a coroutine. Each gen.ret writes a word of what its generator returns, R or
        # lowering's gret: a str's raw word, a literal word, or a generator whose R is unknown, is
        # rejected)
        snapshot = inspect(ROOT / "tests/programs/generators/gen_value_returned.py", Path(self.temp.name) / "returned")
        for symbol in ("@f.delegate", "@f.main"):
            self.assertEqual(self.status(copy.deepcopy(snapshot), symbol), "accepted")
        def returned(fn):
            producers = {f"%t{n}": op for _, _, op in self.operations(fn) for n in op["results"]}
            op = next(op for _, _, op in self.operations(fn) if op["op"] == "gen.ret" and op["operands"])
            box = producers[op["operands"][0]["value"]]
            while not (box["op"] == "rt" and box["text"] == "ubox"):
                box = producers[box["operands"][0]["value"]]
            return op, box
        for case in ("raw str word", "literal word", "unknown result"):
            with self.subTest(case=case):
                mutated = copy.deepcopy(snapshot)
                sub = self.function(mutated, "@f.sub_union")
                op, box = returned(sub)
                if case == "unknown result":
                    mutated["lowering"]["functions"]["@f.sub_union"]["gret"] = ""
                else:
                    word = box["operands"][1]["value"] if case == "raw str word" else "5"
                    op["operands"][0] = {"value": word, "type": "%slot"}
                self.assertEqual(self.status(mutated, "@f.delegate"), "rejected")


if __name__ == "__main__":
    unittest.main()
