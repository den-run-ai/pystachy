"""Optional attempts declined where they were made compile what a restart compiles (#1804).

A function body in which an optional attempt fails is compiled again from the state its
compile started from (Gen.redeclined, Gen.tried_back), instead of the whole program. Each
case compiles a program twice under the hosted compiler, once so and once with every such
decline turned into the restart it replaces, and requires the same IR from fewer attempts.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]

RUN = textwrap.dedent("""\
    import sys
    sys.path.insert(0, {root!r})
    sys.setrecursionlimit(20000)
    from src.pystachy_compiler import diagnostics, driver
    from src.pystachy_compiler.gen import Gen
    attempts = [0]
    program = Gen.program
    def counted(self, mods):
        attempts[0] += 1
        return program(self, mods)
    Gen.program = counted
    if sys.argv[2] == "restart":
        Gen.declined_at = lambda self, t, attempt, retry: False
    path = sys.argv[1]
    diagnostics.SRC = path
    ir = driver.compile_program(path, open(path).read(), driver.program_dirs(path, {root!r}), "")
    open(sys.argv[3], "w").write(ir)
    print(attempts[0])
""")

# #816: the first comparison's attempt types the global xs before it is declined; B.__eq__,
# compiled after it, must still see xs untyped and compile for a str
GLOBAL = """\
# pystachy: dynamic-any
from typing import Any

xs: list[int] = []


class A:
    def __init__(self):
        self.items = [1]

    def __eq__(self, other):
        if isinstance(other, int):
            xs.append(1)
        return self.items == other.items


class B:
    def __eq__(self, other):
        if isinstance(other, str):
            xs.append("s")
            return True
        return False


a: Any = A()
b: Any = B()
s: Any = "x"
print(b == s, a == 1)
"""

# builtin calls through Any values whose keyword arguments do not compile: each one an
# attempt of its own, all declined in one pass
BUILTINS = """\
# pystachy: dynamic-any
from typing import Any

fs: list[Any] = [int, float, str, list, dict, bool]
for f in fs:
    try:
        print(f(x=1))
    except TypeError as e:
        print("TypeError")
print(int("7"))
"""
# a comparison whose declined attempt boxes a function (cb), and an independent dynamic call that
# dispatches over the boxed function types: the decline takes back the function's DynType with
# its registry entries, or the call's dispatcher reads a constant that no longer exists
FUNCTIONS = """\
# pystachy: dynamic-any
from typing import Any


def helper(x: int) -> int:
    return x


class A:
    def __init__(self):
        self.items = [1]

    def __eq__(self, other):
        if isinstance(other, int):
            cb: Any = helper
        return self.items == other.items


a: Any = A()
f: Any = int
print(a == 1, f("3"))
"""


class DeclinedHere(unittest.TestCase):
    def compile(self, path, how, directory):
        out = Path(directory) / f"{how}.ll"
        script = Path(directory) / "run.py"
        script.write_text(RUN.format(root=str(ROOT)))
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
        env["PYSTACHY_IRCHECK"] = "0"
        done = subprocess.run([sys.executable, "-I", str(script), str(path), how, str(out)], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=600)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        return int(done.stdout.strip()), out.read_text()

    def same(self, source):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.py"
            path.write_text(source)
            here, ir = self.compile(path, "here", directory)
            restarts, legacy = self.compile(path, "restart", directory)
        self.assertEqual(here, 1)
        self.assertGreater(restarts, 1)
        self.assertEqual(ir, legacy)

    def test_a_declined_attempt_leaves_no_global_type(self):
        self.same(GLOBAL)

    def test_many_declines_take_one_pass(self):
        self.same(BUILTINS)

    def test_a_declined_attempt_leaves_no_boxed_function_type(self):
        self.same(FUNCTIONS)

    def test_back_out_takes_back_what_the_body_made(self):
        # (registries that a body adds to and counters it moves, which the compile again makes
        # anew: an entry left behind would stop it making a reflection record, a dispatcher or an
        # inherited method's own body again, or void a narrowed attribute by a discarded store)
        sys.path.insert(0, str(ROOT))
        from src.pystachy_compiler.dynamic import gen_tried_back
        from src.pystachy_compiler.gen import Gen
        from src.pystachy_compiler.syntax import Node

        class Method:
            pending = False

        g = Gen()
        g.reflrecs["@pys.refl.c.Kept"] = None
        g.path_stamp("akept")
        t = g.tried()
        before = (dict(g.reflrecs), dict(g.pstamps), g.pseq, g.pcall, g.soft, g.mcall, g.ngenexp, g.fieldnames)
        g.reflrecs["@pys.refl.c.Made"] = None
        g.dispatchers["Made.m()"] = None
        g.gidbox["made"] = "int"
        g.ncand["made"] = True
        g.aliases["Made"] = "typing.Made"
        g.dynfuncs.append("fn[f:made]")
        g.dynfnt["fn[f:made]"] = "@dtf.0"
        for registry in (g.genreads, g.ocmp, g.one, g.xobj, g.hcls, g.xcls, g.xctors, g.xvals, g.xmods, g.xtypes):
            registry["Made"] = True
        g.xsigs["made"] = 0
        g.vnodes.append(None)
        g.path_stamp("akept")
        g.path_stamp("amade")
        g.path_void()
        g.soft = Node("list", "", 1)
        g.mcall = Node("call", "", 1)
        g.ngenexp += 1
        g.fieldnames = True
        method = Method()
        g.materialized.append(method)
        gen_tried_back(g, t)
        self.assertEqual((dict(g.reflrecs), dict(g.pstamps), g.pseq, g.pcall, g.soft, g.mcall, g.ngenexp, g.fieldnames), before)
        self.assertEqual((g.dispatchers, g.gidbox, g.ncand, g.aliases, g.vnodes, g.materialized), ({}, {}, {}, {}, [], []))
        self.assertEqual((g.dynfuncs, g.dynfnt, g.genreads, g.ocmp, g.one, g.xobj, g.hcls, g.xcls, g.xctors, g.xvals, g.xmods,
                          g.xsigs, g.xtypes), ([], {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}))
        self.assertTrue(method.pending)

    def test_corpus_declines_match_restarts(self):
        for name in ["tests/programs/inference/dynany_cmp_alias_fields.py",
                     "tests/programs/inference/dynany_bytearray_eq_other.py",
                     "tests/programs/inference/dynany_class_construct_binding.py"]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                here, ir = self.compile(ROOT / name, "here", directory)
                restarts, legacy = self.compile(ROOT / name, "restart", directory)
                self.assertEqual(here, 1)
                self.assertGreater(restarts, 1)
                self.assertEqual(ir, legacy)


if __name__ == "__main__":
    unittest.main()
