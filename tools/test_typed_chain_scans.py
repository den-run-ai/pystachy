"""A chained assignment through nested property setters scans each setter once (#2191)."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler.loader import Loader


def setters(n, chain="self.p{j} = self.b{i} = v", names=("p",)):
    # Each setter stores through the next property (or properties) in a chained assignment:
    # self.p1 = self.b0 = v by default; its backing field b{i} is declared in __init__.
    lines = ["class C:", "    def __init__(self) -> None:"]
    lines += [f"        self.b{i} = 0" for i in range(n)]
    lines += ["        self.p0 = 1"]
    for i in range(n):
        for name in names if i > 0 else ("p",):
            lines += ["    @property", f"    def {name}{i}(self) -> int:", f"        return self.b{i}",
                      f"    @{name}{i}.setter", f"    def {name}{i}(self, v: int) -> None:",
                      "        " + (chain.format(i=i, j=i + 1) if i + 1 < n else f"self.b{i} = v")]
    lines += ["c = C()", f"print(c.b0, c.b{n - 1})", ""]
    return "\n".join(lines)


def scans(n, **shape):
    calls = []
    real = Gen.scan_fields

    def counted(self, *args, **kwargs):
        calls.append(1)
        return real(self, *args, **kwargs)

    with patch.object(Gen, "scan_fields", counted):
        Gen().program(Loader([]).program("chain_scans.py", setters(n, **shape)))
    return len(calls)


class ChainScanTests(unittest.TestCase):
    def test_nested_setter_chains_scan_linearly(self):
        # The first target's setter is scanned where the store is declared, not again by the
        # loop over the chain's targets: a second scan doubled the work at each nesting level.
        small = scans(6)
        large = scans(12)
        self.assertLess(large, small * 3)

    def test_repeated_property_targets_scan_linearly(self):
        # self.p1 = self.p1 = v: the second target's setter assigns no field left to declare,
        # so it is not scanned again after the first target's scan.
        small = scans(6, chain="self.p{j} = self.p{j} = v")
        large = scans(12, chain="self.p{j} = self.p{j} = v")
        self.assertLess(large, small * 3)

    def test_shared_property_targets_scan_linearly(self):
        # self.p1 = self.q1 = v, whose setters both store through p2 and q2: each is scanned
        # once, not once for each target whose setter reaches it.
        small = scans(6, chain="self.p{j} = self.q{j} = v", names=("p", "q"))
        large = scans(12, chain="self.p{j} = self.q{j} = v", names=("p", "q"))
        self.assertLess(large, small * 3)


if __name__ == "__main__":
    unittest.main()
