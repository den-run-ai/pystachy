"""Names and lists the compiler shares to keep collections cheap say what the ones it made did.

A collection marks every live object, and the program's IR stays live until it is lowered, so
the compiler shares a value's name %t<n> (ir.tmpname), a block's label L<n> (ir.labelname) and a
block's predecessor lists of no block and of one block (optimizations.gen_preds), and reads a
value's number from its name without slicing it (ir.tmp_number) (#1181). The ops of a function the
frontend completed share one Val for each plain operand (ir.share_operands). These tests hold each
to what the code it replaced computed, and hold the shared lists and operands to staying as they are.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.pystachy_compiler import ir, optimizations  # noqa: E402
from src.pystachy_compiler.ir import Blk, Ins, Loop, Val  # noqa: E402


def old_tmp_number(v: str) -> int:
    # the parse tmp_number replaced: int(v[2:]) where v is %t followed by digits
    return int(v[2:]) if v.startswith("%t") and v[2:].isdigit() else -1


def block(label: str, targets: list[str], handler: str = "") -> Blk:
    b = Blk(label)
    last = Ins("br" if len(targets) <= 1 else "cbr", "", "")
    last.b = targets
    b.code = [last]
    b.handler = handler
    return b


class Fn:
    def __init__(self, blocks: list[Blk]):
        self.blocks = blocks
        self.loops: list[Loop] = []


def op(name: str, operands: list[Val]) -> Ins:
    i = Ins(name, "", "")
    i.a = operands
    return i


def old_preds(fn: Fn) -> dict[str, list[int]]:
    # gen_preds as it was: a list of its own for every block
    pl: dict[str, list[int]] = {}
    for b in fn.blocks:
        pl[b.label] = []
    for j in range(len(fn.blocks)):
        code = fn.blocks[j].code
        for l in code[len(code) - 1].b:
            if j not in pl[l]:
                pl[l].append(j)
        h = fn.blocks[j].handler
        if h != "" and h in pl and j not in pl[h]:
            pl[h].append(j)
    return pl


class SharedIrTest(unittest.TestCase):
    def test_tmp_number_reads_what_the_slice_read(self):
        names = [ir.tmpname(n) for n in (0, 1, 9, 10, 99, 12345)]
        names += ["%t", "%tx", "%t1.2", "%t1x", "%t-1", "%t+1", "%t 1", "%a3", "%k0", "@t1",
                  "%t01", "%t007", "t12", "", "%", "%x.def.3", "%t" + "9" * 18]
        for v in names:
            with self.subTest(v=v):
                self.assertEqual(ir.tmp_number(v), old_tmp_number(v))

    def test_tmp_number_rejects_a_number_past_int64(self):
        # %t and 19 digits or more names no value (the slice made a number no table holds)
        self.assertEqual(ir.tmp_number("%t" + "9" * 19), -1)

    def test_labelname_is_shared_and_says_l_n(self):
        for n in (0, 1, 7, 300):
            self.assertEqual(ir.labelname(n), f"L{n}")
            self.assertIs(ir.labelname(n), ir.labelname(n))
        self.assertEqual(ir.labelname(-2), "L-2")
        for n in range(len(ir.LABELNAMES)):
            self.assertEqual(ir.LABELNAMES[n], f"L{n}")

    def test_preds_say_what_lists_of_their_own_said(self):
        shapes = [
            [block("entry", ["L1"]), block("L1", ["L2", "L3"]), block("L2", ["L4"]),
             block("L3", ["L4"]), block("L4", [])],
            # both arms to one block, a self loop, a handler, and a block no branch reaches
            [block("entry", ["L1", "L1"]), block("L1", ["L1", "L2"], "L5"), block("L2", ["L1"], "L5"),
             block("L3", ["L1"]), block("L5", [])],
        ]
        for fn in [Fn(s) for s in shapes]:
            pl = optimizations.gen_preds(None, fn)
            self.assertEqual(pl, old_preds(fn))
            for l, ps in pl.items():
                if len(ps) == 0:
                    self.assertIs(ps, ir.NONUMS)
                elif len(ps) == 1:
                    self.assertIs(ps, ir.one_num(ps[0]))
        self.assertEqual(ir.NONUMS, [])
        self.assertTrue(ir.one_nums_intact())

    def test_a_third_predecessor_grows_a_list_of_its_own(self):
        fn = Fn([block("entry", ["L3"]), block("L1", ["L3"]), block("L2", ["L3"]), block("L3", [])])
        pl = optimizations.gen_preds(None, fn)
        self.assertEqual(pl["L3"], [0, 1, 2])
        self.assertEqual(ir.NONUMS, [])
        self.assertTrue(ir.one_nums_intact())

    def tearDown(self):
        ir.OPERANDS.clear()

    def test_plain_operands_are_shared_across_ops_and_functions(self):
        x, y = Val("%t1", "int"), Val("%t1", "int")
        lit = Val("1", "int")
        lit.lit = True
        held = Val("%t2", "int")
        held.idslot = "%x.box.0"
        b1 = Blk("entry")
        b1.code = [op("add", [x, Val("1", "int")]), op("add", [y, lit]), op("ret", [held])]
        b2 = Blk("entry")
        b2.code = [op("add", [Val("%t1", "int"), Val("%t1", "float")])]
        f1, f2 = Fn([b1]), Fn([b2])
        ir.share_operands(f1)
        ir.share_operands(f2)
        first, second, third = b1.code[0].a, b1.code[1].a, b2.code[0].a
        self.assertIs(first[0], second[0])
        self.assertIs(first[0], third[0])
        # (a Val of the table's own, which no caller holds)
        self.assertIsNot(first[0], x)
        self.assertIsNot(first[0], y)
        self.assertEqual((first[0].v, first[0].t), ("%t1", "int"))
        self.assertIsNot(third[1], third[0])
        self.assertEqual((third[1].v, third[1].t), ("%t1", "float"))
        # (a literal and an identity snapshot keep Vals of their own)
        self.assertIs(second[1], lit)
        self.assertIs(b1.code[2].a[0], held)
        self.assertIsNot(first[1], lit)
        self.assertTrue(ir.operands_intact())

    def test_renaming_makes_new_vals_and_leaves_shared_ones(self):
        b = Blk("entry")
        b.code = [op("add", [Val("%t-1", "int"), Val("%t3", "int")]), op("ret", [Val("%t-1", "int")])]
        fn = Fn([b])
        lp = Loop("range", "L1", "L2", "L3", "L4")
        lp.stop = Val("%t-1", "int")
        lp.seqs = [Val("%t3", "list[int]"), Val("%t-1", "list[int]")]
        fn.loops = [lp]
        ir.share_operands(fn)
        shared = b.code[0].a[0]
        names = {"%t-1": "%t9"}
        for i in b.code:
            for j in range(len(i.a)):
                if i.a[j].v in names:
                    i.a[j] = i.a[j].renamed(names[i.a[j].v])
        ir.rename_loops(fn, names)
        self.assertEqual([i.a[0].v for i in b.code], ["%t9", "%t9"])
        self.assertEqual(shared.v, "%t-1")
        self.assertEqual((lp.stop.v, lp.stop.t), ("%t9", "int"))
        self.assertEqual([(v.v, v.t) for v in lp.seqs], [("%t3", "list[int]"), ("%t9", "list[int]")])
        self.assertTrue(ir.operands_intact())

    def test_renamed_keeps_the_facts(self):
        v = Val("%t4", "int")
        v.lit, v.infer_from = True, "f"
        v.idslot, v.idheld, v.idgen, v.idcounter = "%x.box.1", "%t2", 3, "%c.0"
        v.idversion, v.idexact, v.idfrom = "%t5", True, "%t6"
        w = v.renamed("%t7")
        self.assertIsNot(w, v)
        facts = ["t", "lit", "infer_from", "idslot", "idheld", "idgen", "idcounter", "idversion", "idexact", "idfrom"]
        self.assertEqual([getattr(w, f) for f in facts], [getattr(v, f) for f in facts])
        self.assertEqual((v.v, w.v), ("%t4", "%t7"))

    def test_a_shared_operand_changed_in_place_is_caught(self):
        b = Blk("entry")
        b.code = [op("add", [Val("%t1", "int"), Val("%t2", "int")])]
        ir.share_operands(Fn([b]))
        for change in ("v", "t", "lit", "idslot"):
            with self.subTest(change=change):
                a = b.code[0].a[0]
                old = getattr(a, change)
                setattr(a, change, True if change == "lit" else "%t8")
                self.assertFalse(ir.operands_intact())
                setattr(a, change, old)
                self.assertTrue(ir.operands_intact())


if __name__ == "__main__":
    unittest.main()
