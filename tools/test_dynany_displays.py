"""Bound the compile work of displays nested deep in a module that opts in to dynamic Any.

Each level of such a display decides from dry runs of its items whether they share a type
(Gen.dyn_mixed), and a dry run compiles the levels inside it. Remembering, for the statement, each
item's dry-run type, its empty-display answer and its := names (Gen.dyn_memo), and not compiling
again inside a dry run an item whose type it has (gen_expr), keeps the calls of those steps linear
in the depth: they grew with its cube (#781). Calls are counted by cProfile in the CPython-hosted
compiler, which does not depend on the machine or its load.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COUNT = r'''
import cProfile, os, pstats, sys
root, prog, steps = sys.argv[1], sys.argv[2], sys.argv[3:]
sys.path.insert(0, root)
os.chdir(root)
sys.argv = ["pystachy.py", "ir", prog, "-o", os.devnull]
profile = cProfile.Profile()
try:
    profile.runctx(compile(open("pystachy.py").read(), "pystachy.py", "exec"), {"__name__": "__main__"}, {})
except SystemExit as e:
    if e.code not in (0, None):
        raise
counts = {}
for (_, _, name), (_, calls, _, _, _) in pstats.Stats(profile).stats.items():
    counts[name] = counts.get(name, 0) + calls
print(" ".join(f"{k}={counts.get(k, 0)}" for k in steps))
'''
STEPS = ["gen_dry", "gen_dyn_mixed", "gen_dyn_untyped_empty", "gen_dyn_untyped_items", "walrus_names"]


def program(depth):
    return "\n".join(["# pystachy: dynamic-any", "l = " + "[" * depth + "1" + "]" * depth,
                      "d = " + '{"k": ' * depth + "2" + "}" * depth, "print(len(l), len(d))", ""])


def counts(depth):
    with tempfile.TemporaryDirectory() as tmp:
        prog = Path(tmp) / "nested.py"
        prog.write_text(program(depth))
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
        out = subprocess.run([sys.executable, "-c", COUNT, str(ROOT), str(prog)] + STEPS, env=env,
                             capture_output=True, text=True, timeout=600)
        if out.returncode != 0:
            raise AssertionError(out.stdout + out.stderr)
        return {k: int(v) for k, v in (kv.split("=") for kv in out.stdout.split())}


class NestedDisplayWork(unittest.TestCase):
    def test_steps_grow_linearly_with_depth(self):
        small, large = counts(50), counts(100)
        for step in STEPS:
            with self.subTest(step=step):
                self.assertGreater(large[step], 0)
                # (twice the depth: at most 2.2 times the calls, where the cube gave 8)
                self.assertLessEqual(large[step], 2.2 * small[step] + 50, (small[step], large[step]))


if __name__ == "__main__":
    unittest.main()
