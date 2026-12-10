"""Layout reads become machine ops before a function is printed, with the same LLVM.

legacy() holds the text that lowering.py printed for each layout read before the machine
stage existed: the stage and the machine printer together must still give it.
"""
from contextlib import redirect_stderr
from io import StringIO
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler.ir_module import IRModule
from src.pystachy_compiler.ir import Blk, FnInfo, IFn, Ins, Loop, Val
from src.pystachy_compiler.ircheck import RESULT_NUMBERS
from src.pystachy_compiler.loader import Loader
from src.pystachy_compiler.machine_ir import WORD_READS, machine_ops
from src.pystachy_compiler.specs import IROPS
from src.pystachy_compiler.syntax import Node

READS = {
    "list.len": ("int", "list[int]", ""),
    "union.tag": ("int", "union[int,float]", ""),
    "dyn.type": ("dyntype", "dyn", ""),
    "union.payload": ("%slot", "union[int,float]", "int"),
    "union.raw": ("%slot", "union[int,float]", ""),
    "dyn.payload": ("%slot", "dyn", "int"),
    "dyn.raw": ("%slot", "dyn", ""),
}

SOURCE = """
def size(xs: list[int]) -> int:
    return len(xs)

def as_float(v: int | float) -> float:
    if isinstance(v, int):
        return float(v)
    return v

print(size([1, 2, 3]), as_float(2), as_float(1.5))
"""


def read(op, value="%a0", first=1, line=0):
    t, receiver, member = READS[op]
    i = Ins(op, t, member)
    i.line = line
    i.a = [Val(value, receiver)]
    i.r = [first] if WORD_READS[op] == 0 else [first, first + 1]
    return i


def legacy(i):
    if i.op == "list.len" or i.op == "union.tag":
        return [f"  %t{i.r[0]} = load i64, ptr {i.a[0].v}"]
    if i.op == "dyn.type":
        return [f"  %t{i.r[0]} = load ptr, ptr {i.a[0].v}"]
    return [f"  %t{i.r[0]} = getelementptr i64, ptr {i.a[0].v}, i64 1",
            f"  %t{i.r[1]} = load i64, ptr %t{i.r[0]}"]


def function(blocks):
    fn = IFn(FnInfo("machine", "@machine", Node("def", "machine", 1), ""))
    fn.blocks = []
    for label, code in blocks:
        b = Blk(label)
        b.code = code
        fn.blocks.append(b)
    fn.n = max([n for b in fn.blocks for i in b.code for n in i.r] + [0])
    return fn


def branch(label):
    i = Ins("br", "", "")
    i.b = [label]
    return i


class MachineOpsTests(unittest.TestCase):
    def test_table_names_registered_ops_with_their_result_numbers(self):
        self.assertEqual(sorted(WORD_READS), sorted(READS))
        for op, word in WORD_READS.items():
            with self.subTest(op=op):
                self.assertIn(op, IROPS)
                self.assertEqual(RESULT_NUMBERS[op], 1 if word == 0 else 2)

    def test_each_read_prints_the_text_its_own_lowering_did(self):
        for op in READS:
            for value, first in (("%a0", 1), ("%t41", 42), ("@g.items", 7)):
                with self.subTest(op=op, value=value):
                    i = read(op, value, first)
                    g = Gen().ir_module()
                    fn = function([("entry", [])])
                    for machine in machine_ops(i):
                        g.lower_ins(fn, machine)
                    self.assertEqual(g.llvm.out, legacy(i))

    def test_first_word_is_one_typed_load(self):
        for op in ("list.len", "union.tag", "dyn.type"):
            with self.subTest(op=op):
                i = read(op, "%t3", 9, line=77)
                load, = machine_ops(i)
                self.assertEqual((load.op, load.t, load.s, load.x, load.k, load.b), ("mach.load", READS[op][0], "", "", 0, []))
                self.assertEqual([(a.v, a.t) for a in load.a], [("%t3", "%ptr")])
                self.assertEqual((load.r, load.line), ([9], 77))

    def test_later_word_is_an_address_and_a_slot_load(self):
        for op in ("union.payload", "union.raw", "dyn.payload", "dyn.raw"):
            with self.subTest(op=op):
                i = read(op, "%t3", 9, line=77)
                addr, load = machine_ops(i)
                self.assertEqual((addr.op, addr.t, addr.s, addr.x, addr.k, addr.b), ("mach.addr", "%ptr", "int", "", 0, []))
                self.assertEqual([(a.v, a.t) for a in addr.a], [("%t3", "%ptr"), ("1", "int")])
                self.assertEqual((load.op, load.t, load.s), ("mach.load", "%slot", ""))
                self.assertEqual([(a.v, a.t) for a in load.a], [("%t9", "%ptr")])
                self.assertEqual((addr.r, load.r, addr.line, load.line), ([9], [10], 77, 77))

    def test_the_read_itself_is_left_as_it_was(self):
        i = read("union.payload", "%a0", 5, line=3)
        machine_ops(i)
        self.assertEqual((i.op, i.t, i.s, i.r, i.line), ("union.payload", "%slot", "int", [5, 6], 3))
        self.assertEqual([(a.v, a.t) for a in i.a], [("%a0", "union[int,float]")])


class MachineStageTests(unittest.TestCase):
    def test_stage_rewrites_only_blocks_that_hold_a_read(self):
        ret = Ins("ret.none", "", "")
        phi = Ins("phi", "int", "")
        phi.a = [Val("0", "int")]
        phi.b = ["entry"]
        phi.r = [1]
        length = read("list.len", "%a0", 2)
        payload = read("dyn.payload", "%a1", 3)
        entry = [branch("reads")]
        reads = [phi, length, payload, branch("plain")]
        plain = [ret]
        fn = function([("entry", entry), ("reads", reads), ("plain", plain)])
        n = fn.n
        Gen().ir_module().machine_ir(fn)
        self.assertIs(fn.blocks[0].code, entry)
        self.assertIs(fn.blocks[2].code, plain)
        self.assertIsNot(fn.blocks[1].code, reads)
        self.assertEqual([i.op for i in fn.blocks[1].code], ["phi", "mach.load", "mach.addr", "mach.load", "br"])
        self.assertIs(fn.blocks[1].code[0], phi)
        self.assertIs(fn.blocks[1].code[-1], reads[-1])
        self.assertEqual([i.r for i in fn.blocks[1].code], [[1], [2], [3], [4], []])
        self.assertEqual(fn.n, n)
        # (the caller's own list of the block's ops still holds the reads)
        self.assertEqual([i.op for i in reads], ["phi", "list.len", "dyn.payload", "br"])

    def test_stage_is_idempotent(self):
        fn = function([("entry", [read("union.tag"), Ins("ret.none", "", "")])])
        g = Gen().ir_module()
        g.machine_ir(fn)
        code = fn.blocks[0].code
        g.machine_ir(fn)
        self.assertIs(fn.blocks[0].code, code)

    def test_printer_takes_no_layout_read(self):
        for op in READS:
            with self.subTest(op=op):
                errors = StringIO()
                with redirect_stderr(errors), self.assertRaises(SystemExit):
                    Gen().ir_module().lower_ins(function([("entry", [])]), read(op))
                self.assertIn("no lowering for IR op " + op, errors.getvalue())

    def test_lowering_a_function_runs_the_stage_first(self):
        i = read("dyn.raw", "%a0", 1)
        fn = function([("entry", [i, Ins("ret.none", "", "")])])
        g = Gen().ir_module()
        g.lower(fn)
        text = "\n".join(g.llvm.out).split("\n")
        for line in legacy(i):
            self.assertIn(line, text)
        self.assertEqual([x.op for x in fn.blocks[0].code], ["mach.addr", "mach.load", "ret.none"])


def op(name, t, s, operands, numbers, labels=()):
    i = Ins(name, t, s)
    i.a = [Val(v, ty) for v, ty in operands]
    i.r = list(numbers)
    i.b = list(labels)
    return i


def cast_function(cast):
    """A function whose frontend made values 1 to 3 (and, with cast, the cast 4 after them), to
    which a pass then added a value and a block (numbered after them, as a pass numbers)."""
    first = 5 if cast else 4
    code = [op("mach.load", "%ptr", "", [("%a0", "%ptr")], [1])]
    if cast:
        code.append(op("cast", "&int", "bits", [("%t1", "%ptr")], [4]))
    code += [op("mem.load", "int", "", [("%t4" if cast else "%t1", "&int")], [2]),
             op("num.cmp", "bool", "<", [("%t2", "int"), ("0", "int")], [3]),
             op("scalar.bin", "int", "add", [("%t2", "int"), ("1", "int")], [first]),
             op("cbr", "", "", [("%t3", "bool")], [], [f"L{first + 1}", f"L{first + 1}"])]
    fn = function([("entry", code), (f"L{first + 1}", [op("ret", "", "", [(f"%t{first}", "int")], [])])])
    fn.f.params, fn.f.ptypes, fn.f.ret, fn.ps = ["p"], ["%ptr"], "int", [0]
    fn.casts = [4] if cast else []
    fn.n = first + 1  # (its label's number, the last it has)
    return fn


class CastErasureTests(unittest.TestCase):
    """Lowering erases casts with their numbers: the LLVM text is the one without them."""

    def lowered(self, fn):
        g = Gen().ir_module()
        g.lower(fn)
        return "\n".join(g.llvm.out)

    def test_a_cast_and_its_number_go(self):
        fn = cast_function(True)
        text = self.lowered(fn)
        self.assertEqual(text, self.lowered(cast_function(False)))
        self.assertNotIn("cast", [i.op for b in fn.blocks for i in b.code])
        self.assertIn("  %t2 = load i64, ptr %t1", text)  # (the load reads what the cast cast)
        self.assertIn("  %t4 = add i64 %t2, 1", text)  # (the pass's value, numbered as without the cast)
        self.assertEqual((fn.n, fn.casts, fn.blocks[1].label), (5, [], "L5"))

    def test_a_dropped_casts_number_goes_too(self):
        fn = cast_function(True)
        fn.blocks[0].code.pop(1)
        fn.blocks[0].code[1].a[0] = Val("%t1", "&int")  # (a pass dropped the cast: no op names it any more)
        self.assertEqual(self.lowered(fn), self.lowered(cast_function(False)))

    def test_casts_are_numbered_after_the_functions_values(self):
        g = Gen()
        word = Val(g.mload("%ptr", "%a0"), "%ptr")
        cell = g.cast(word, "&int", "bits")
        value = g.mem_load(cell)
        self.assertTrue(cell.v.startswith("%t-"))  # (below zero while the function is built)
        last = g.n
        g.number_casts()
        cast, = [i for i in g.fn.blocks[0].code if i.op == "cast"]
        self.assertEqual((cast.r, g.n, g.fn.casts), ([last + 1], last + 1, [last + 1]))
        load, = [i for i in g.fn.blocks[0].code if i.op == "mem.load"]
        self.assertEqual((load.a[0].v, load.r), (f"%t{last + 1}", [int(value.v[2:])]))

    def test_a_loops_values_name_its_numbered_casts(self):
        # (a loop's stop, sequences and indexes are values, which the loop passes read by name)
        g = Gen()
        word = g.cast(Val(g.mload("%slot", "%a0"), "%slot"), "int", "bits")
        lp = Loop("seq", "L1", "L2", "L3", "L4")
        lp.stop = Val(word.v, "int")
        lp.idx = [word.v]
        g.fn.loops.append(lp)
        g.number_casts()
        cast, = [i for i in g.fn.blocks[0].code if i.op == "cast"]
        self.assertEqual((lp.stop.v, lp.idx), (f"%t{cast.r[0]}", [f"%t{cast.r[0]}"]))

    def test_calls_that_return_slots_keep_their_marks(self):
        # (Gen.vcalls marks a call that returns its tuple's slots by its function and value: the mark
        # goes with its number, also where a call's new name is another's old one, the other's
        # block coming later)
        code = [op("mach.load", "%ptr", "", [("%a0", "%ptr")], [1]),
                op("cast", "&int", "bits", [("%t1", "%ptr")], [2]),
                op("call", "tuple[int,int]", "@pair", [], [4]),
                op("call", "tuple[int,int]", "@pair", [], [3]),
                Ins("ret.none", "", "")]
        fn = function([("entry", code)])
        fn.f.params, fn.f.ptypes, fn.ps = ["p"], ["%ptr"], [0]
        fn.casts = [2]
        g = Gen().ir_module()
        g.vcalls = {"@machine %t4": True, "@machine %t3": True, "@other %t3": True}
        g.erase_casts(fn)
        self.assertEqual([i.r for i in fn.blocks[0].code if i.op == "call"], [[3], [2]])
        self.assertEqual(sorted(g.vcalls), ["@machine %t2", "@machine %t3", "@other %t3"])


class MachineCheckTests(unittest.TestCase):
    def rejected(self, fn):
        errors = StringIO()
        with redirect_stderr(errors), self.assertRaises(SystemExit):
            Gen().ir_module().verify_machine(fn)
        return errors.getvalue()

    def test_check_accepts_what_the_stage_makes(self):
        fn = function([("entry", [read(op, "%a0", 2 * n + 1) for n, op in enumerate(READS)] + [Ins("ret.none", "", "")])])
        g = Gen().ir_module()
        with patch.dict(os.environ, {"PYSTACHY_IRCHECK": "1"}):
            g.machine_ir(fn)
        g.verify_machine(fn)

    def test_check_rejects_a_read_the_stage_left(self):
        fn = function([("entry", [read("union.payload"), Ins("ret.none", "", "")])])
        self.assertIn("union.payload left after machine lowering", self.rejected(fn))

    def test_check_rejects_malformed_machine_ops(self):
        for change, message in ((lambda i: setattr(i, "a", [Val("%a0", "dyn")]), "needs a machine pointer address"),
                                (lambda i: setattr(i, "t", "%ovf"), "needs a machine storage value type"),
                                (lambda i: setattr(i, "r", [1, 2]), "with 2 numbers"),
                                (lambda i: setattr(i, "s", "bytes"), "invalid value or memory metadata")):
            with self.subTest(message=message):
                load, = machine_ops(read("list.len"))
                change(load)
                self.assertIn(message, self.rejected(function([("entry", [load, Ins("ret.none", "", "")])])))

    def test_slot_load_is_machine_ir_only(self):
        _, load = machine_ops(read("dyn.payload"))
        fn = function([("entry", [load, Ins("ret.none", "", "")])])
        Gen().ir_module().verify_machine(fn)
        errors = StringIO()
        with redirect_stderr(errors), self.assertRaises(SystemExit):
            Gen().verify(fn, False)
        self.assertIn("mach.load needs a machine storage value type", errors.getvalue())


class CompiledProgramTests(unittest.TestCase):
    def test_compiled_reads_are_lowered_checked_and_printed_as_before(self):
        before = {}
        after = {}
        stage = IRModule.machine_ir

        def capture(g, fn):
            before[fn.f.name] = [i for b in fn.blocks for i in b.code]
            stage(g, fn)
            after[fn.f.name] = [i for b in fn.blocks for i in b.code]

        with patch.dict(os.environ, {"PYSTACHY_IRCHECK": "1"}), patch.object(IRModule, "machine_ir", capture):
            ir = Gen().program(Loader([]).program("machine.py", SOURCE))
        text = ir.split("\n")
        reads = [i for name in before for i in before[name] if i.op in WORD_READS]
        self.assertIn("list.len", [i.op for i in before["size"]])
        self.assertIn("union.tag", [i.op for i in before["as_float"]])
        self.assertTrue(any(WORD_READS[i.op] == 1 for i in before["as_float"] if i.op in WORD_READS))
        for name in after:
            self.assertEqual([i.op for i in after[name] if i.op in WORD_READS], [])
            # every other op is the same object, in the same order
            self.assertEqual([id(i) for i in after[name] if not i.op.startswith("mach.")],
                             [id(i) for i in before[name] if i.op not in WORD_READS and not i.op.startswith("mach.")])
        for i in reads:
            for line in legacy(i):
                self.assertIn(line, text)


if __name__ == "__main__":
    unittest.main()
