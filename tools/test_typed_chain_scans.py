"""A chained assignment through nested property setters scans each setter once (#2191)."""
import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pystachy_compiler import declarations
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


def scans(n, rejected=False, **shape):
    calls = []
    real = Gen.scan_fields

    def counted(self, *args, **kwargs):
        calls.append(1)
        return real(self, *args, **kwargs)

    with patch.object(Gen, "scan_fields", counted):
        if rejected:
            # (the scan comes first; the program's error after it, kept off the test's output)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with unittest.TestCase().assertRaises(SystemExit):
                    Gen().program(Loader([]).program("chain_scans.py", setters(n, **shape)))
        else:
            Gen().program(Loader([]).program("chain_scans.py", setters(n, **shape)))
    return len(calls)


def lookahead(n):
    # self.a = self.b = 1 before a store through nested setters that each store through the next
    # property twice, and a later annotation of b: the chain's target b looks for that declaration
    lines = ["class C:", "    def __init__(self) -> None:", "        self.a = self.b = 1",
             "        self.p0 = 1", "        self.b: int = 2"]
    for i in range(n):
        lines += ["    @property", f"    def p{i}(self) -> int:", "        return 0",
                  f"    @p{i}.setter", f"    def p{i}(self, v: int) -> None:",
                  f"        self.p{i + 1} = self.p{i + 1} = v" if i + 1 < n else "        pass"]
    lines += ["c = C()", "print(c.a, c.b)", ""]
    return "\n".join(lines)


def searches(n):
    calls = []
    real = declarations.declares_field

    def counted(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    with patch.object(declarations, "declares_field", counted):
        Gen().program(Loader([]).program("chain_lookahead.py", lookahead(n)))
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


    def test_undeclared_setter_fields_scan_linearly(self):
        # A field the scan of a setter never declares (a tuple target's None item) leaves the
        # setter with a field to declare: it is still not scanned again for the repeated target.
        chain = "self.b{i}, self.n{i} = v, None\n        self.p{j} = self.p{j} = v"
        small = scans(6, rejected=True, chain=chain)
        large = scans(12, rejected=True, chain=chain)
        self.assertLess(large, small * 3)

    def test_declaration_lookahead_searches_each_setter_once(self):
        # A setter that two stores reach is searched for the later declaration once, not once
        # for each store: the search doubled at each level.
        small = searches(6)
        large = searches(12)
        self.assertLess(large, small * 3)


if __name__ == "__main__":
    unittest.main()
