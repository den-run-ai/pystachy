"""Bound the compile work of displays nested deep in a module that opts in to dynamic Any.

Each level of such a display decides from dry runs of its items whether they share a type
(Gen.dyn_mixed), and a dry run compiles the levels inside it. Remembering, for the statement, each
item's dry-run type, its empty-display answer and its := names (Gen.dyn_memo), and not compiling
again inside a dry run an item whose type it has (gen_expr), keeps the calls of those steps linear
in the depth: they grew with its cube (#781). A level whose items have no one type compiles them
where an Any value is expected, and the type a dry run gives an item so is remembered too: without
it, compiling such displays grew with the square of the depth. Calls are counted by cProfile in the
CPython-hosted compiler, which does not depend on the machine or its load.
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


def mixed(depth):
    # (each level holds the one inside it and a str, so that its items have no one type)
    l, d = "1", "2"
    for _ in range(depth):
        l, d = "[" + l + ', "x"]', '{"k": ' + d + ', "j": "x"}'
    return "\n".join(["# pystachy: dynamic-any", "l = " + l, "d = " + d, "print(len(l), len(d))", ""])


def counts(text, steps):
    with tempfile.TemporaryDirectory() as tmp:
        prog = Path(tmp) / "nested.py"
        prog.write_text(text)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
        out = subprocess.run([sys.executable, "-c", COUNT, str(ROOT), str(prog)] + steps, env=env,
                             capture_output=True, text=True, timeout=600)
        if out.returncode != 0:
            raise AssertionError(out.stdout + out.stderr)
        return {k: int(v) for k, v in (kv.split("=") for kv in out.stdout.split())}


class NestedDisplayWork(unittest.TestCase):
    def check_linear(self, make, steps):
        small, large = counts(make(50), steps), counts(make(100), steps)
        for step in steps:
            with self.subTest(step=step):
                self.assertGreater(large[step], 0)
                # (twice the depth: at most 2.2 times the calls, where the square gave 4)
                self.assertLessEqual(large[step], 2.2 * small[step] + 50, (small[step], large[step]))

    def test_steps_grow_linearly_with_depth(self):
        self.check_linear(program, STEPS)

    def test_mixed_items_compile_linearly(self):
        # (gen_expr_now compiles an expression; gen_expr answers a dry run's repeat from the memo)
        self.check_linear(mixed, ["gen_expr_now", "gen_dry", "gen_dyn_mixed"])


if __name__ == "__main__":
    unittest.main()
