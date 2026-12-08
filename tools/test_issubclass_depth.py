"""Bound the compile work of issubclass() calls of enum classes nested in each other's arguments.

Such a call is decided from its arguments' types before they are compiled, and a dry run of a call
holding it compiles it again, so that each level of nesting multiplied the dry runs about seven
times. issub_class (builtins.py) remembers each argument's type for the statement (Gen.dyn_dry),
which a dry run then reuses (gen_expr): the dry runs grow linearly with the depth. Calls are counted
by cProfile in the CPython-hosted compiler, which does not depend on the machine or its load.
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
STEPS = ["gen_dry", "gen_expr"]


def program(depth):
    # levels nest alternately in the first argument and in a tuple second argument
    e = "issubclass(Color, Enum)"
    for i in range(depth - 1):
        e = f"issubclass(choose({e}), Enum)" if i % 2 == 0 else f"issubclass(Color, (int, choose({e})))"
    return "\n".join(["from enum import Enum", "", "", "class Color(Enum):", "    RED = 1", "", "",
                      "def choose(x: bool):", "    return Color", "", "", f"print({e})", ""])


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


class NestedIssubclassWork(unittest.TestCase):
    def test_steps_grow_linearly_with_depth(self):
        small, large = counts(20), counts(40)
        for step in STEPS:
            with self.subTest(step=step):
                self.assertGreater(small[step], 0)
                # (twice the depth: at most 2.2 times the calls, where each level multiplied them)
                self.assertLessEqual(large[step], 2.2 * small[step] + 50, (small[step], large[step]))


if __name__ == "__main__":
    unittest.main()
