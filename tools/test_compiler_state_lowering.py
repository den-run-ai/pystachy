"""LLVM attempt state and function scratch cannot leak across their lifetimes.

Lowering's state is the module's (IRModule.llvm): the frontend's Gen holds none."""
import unittest
from unittest.mock import patch

from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler.ir import IFn, Ins, Val
from src.pystachy_compiler.llvm_state import LLVMState
from src.pystachy_compiler.symbols import ClassInfo, FnInfo
from src.pystachy_compiler.syntax import Node


def load_function(name, field):
    f = FnInfo(name, "@" + name, Node("def", name, 1), "")
    f.params = ["value"]
    f.ptypes = ["Box" if field else "%ptr"]
    f.ret = "int"
    fn = IFn(f)
    fn.ps = [0]
    fn.n = 2
    if field:
        address = Ins("field.addr", "&int", "")
        address.a = [Val("%a0", "Box")]
    else:
        address = Ins("mach.addr", "%ptr", "int")
        address.a = [Val("%a0", "%ptr"), Val("0", "%i64")]
    address.r = [1]
    load = Ins("mem.load", "int", "")
    load.a = [Val("%t1", "&int")]
    load.r = [2]
    ret = Ins("ret", "", "")
    ret.a = [Val("%t2", "int")]
    fn.blocks[0].code = [address, load, ret]
    return fn


class LoweringStateTests(unittest.TestCase):
    def test_attempts_own_all_mutable_lowering_state(self):
        self.assertFalse(hasattr(Gen(), "llvm"), "the frontend holds lowering state")
        first, second = Gen().ir_module(), Gen().ir_module()
        self.assertIsNot(first.llvm, second.llvm)
        self.assertIsNot(first.llvm.function, second.llvm.function)
        for owner, other in ((first.llvm, second.llvm),
                             (first.llvm.function, second.llvm.function)):
            for field, value in vars(owner).items():
                if isinstance(value, list):
                    value.append("first attempt")
                    self.assertEqual(getattr(other, field), [], field)
                elif isinstance(value, dict):
                    value["first attempt"] = True
                    self.assertEqual(getattr(other, field), {}, field)
                elif isinstance(value, bool):
                    setattr(owner, field, True)
                    self.assertFalse(getattr(other, field), field)

    def test_function_scratch_is_replaced_without_losing_module_output(self):
        module = Gen().ir_module()
        previous = module.llvm.function
        previous.ftags["%t1"] = ", !tbaa !999"
        previous.vtuples["%t1"] = True
        previous.vslots["%t1 0"] = "old"
        previous.vaggs["%t1"] = "{i64, i64}"
        previous.lowblk = "previous"
        output = module.llvm.out
        output.append("; retained module output")
        module.llvm.entries = True
        module.llvm.tbaa["Box 0"] = 999
        module.lower(load_function("load", False))
        self.assertIsNot(module.llvm.function, previous)
        self.assertEqual(module.llvm.function.lowblk, "entry")
        for field in ("ftags", "vtuples", "vslots", "vaggs"):
            self.assertEqual(getattr(module.llvm.function, field), {}, field)
            self.assertTrue(getattr(previous, field), field)
        self.assertIs(module.llvm.out, output)
        self.assertEqual(output[0], "; retained module output")
        self.assertTrue(module.llvm.entries)
        self.assertEqual(module.llvm.tbaa, {"Box 0": 999})

    def check_field_tags_do_not_escape_function(self):
        module = Gen().ir_module()
        module.opts["fieldtbaa"] = True
        ci = ClassInfo("Box", Node("class", "Box", 1))
        ci.fields = ["value"]
        ci.ftypes = {"value": "int"}
        module.classes["Box"] = ci
        module.lower(load_function("field", True))
        self.assertIn("load i64, ptr %t1, !tbaa !", module.llvm.out[0])
        tags = module.llvm.tbaa.copy()
        module.lower(load_function("raw", False))
        self.assertNotIn("!tbaa", module.llvm.out[1])
        self.assertIn("  %t2 = load i64, ptr %t1\n", module.llvm.out[1])
        self.assertEqual(module.llvm.tbaa, tags)
        self.assertTrue(module.tbaa_nodes())

    def test_field_tags_do_not_escape_function(self):
        self.check_field_tags_do_not_escape_function()

    def test_negative_control_detects_missing_function_reset(self):
        # Without the boundary reset, %t1 in the second function acquires the
        # first function's class-field alias claim, producing unsound LLVM TBAA.
        with patch.object(LLVMState, "begin_function", lambda self: None):
            with self.assertRaisesRegex(AssertionError, "!tbaa.*unexpectedly found"):
                self.check_field_tags_do_not_escape_function()


if __name__ == "__main__":
    unittest.main()
