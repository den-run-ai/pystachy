"""Names and lists the compiler shares to keep collections cheap say what the ones it made did.

A collection marks every live object, and the program's IR stays live until it is lowered, so
the compiler shares a value's name %t<n> (ir.tmpname), a block's label L<n> (ir.labelname) and a
block's predecessor lists of no block and of one block (optimizations.gen_preds), and reads a
value's number from its name without slicing it (ir.tmp_number) (#1181). These tests hold each
to what the code it replaced computed, and hold the shared lists to staying as they are.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.pystachy_compiler import ir, optimizations  # noqa: E402
from src.pystachy_compiler.ir import Blk, Ins  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
