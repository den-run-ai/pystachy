"""A chained assignment through nested property setters scans each setter once (#2191)."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler.loader import Loader


def setters(n):
    # Each setter stores through the next property first, then a field: self.p1 = self.b0 = v.
    lines = ["class C:", "    def __init__(self) -> None:"]
    lines += [f"        self.b{i} = 0" for i in range(n)]
    lines += ["        self.p0 = 1"]
    for i in range(n):
        lines += ["    @property", f"    def p{i}(self) -> int:", f"        return self.b{i}",
                  f"    @p{i}.setter", f"    def p{i}(self, v: int) -> None:",
                  f"        self.p{i + 1} = self.b{i} = v" if i + 1 < n else f"        self.b{i} = v"]
    lines += ["c = C()", f"print(c.b0, c.b{n - 1})", ""]
    return "\n".join(lines)


def scans(n):
    calls = []
    real = Gen.scan_fields

    def counted(self, *args, **kwargs):
        calls.append(1)
        return real(self, *args, **kwargs)

    with patch.object(Gen, "scan_fields", counted):
        Gen().program(Loader([]).program("chain_scans.py", setters(n)))
    return len(calls)


class ChainScanTests(unittest.TestCase):
    def test_nested_setter_chains_scan_linearly(self):
        # The first target's setter is scanned where the store is declared, not again by the
        # loop over the chain's targets: a second scan doubled the work at each nesting level.
        small = scans(6)
        large = scans(12)
        self.assertLess(large, small * 3)


if __name__ == "__main__":
    unittest.main()
