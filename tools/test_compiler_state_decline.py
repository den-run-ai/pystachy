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
    bodies = [0]
    program = Gen.program
    body = Gen.function_body
    def counted(self, mods):
        attempts[0] += 1
        return program(self, mods)
    def compiled(self, f, nodes):
        bodies[0] += 1
        return body(self, f, nodes)
    Gen.program = counted
    Gen.function_body = compiled
    if sys.argv[2] == "restart":
        Gen.declined_at = lambda self, t, attempt, retry: False
    if sys.argv[2] == "unwanted":
        Gen.wanted_at = lambda self, t, retry: False
    path = sys.argv[1]
    diagnostics.SRC = path
    ir = driver.compile_program(path, open(path).read(), driver.program_dirs(path, {root!r}), "")
    open(sys.argv[3], "w").write(ir)
    print(attempts[0], bodies[0])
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

# classes whose isinstance() tests narrow to A | B: the method only A and B define needs it
NESTED = """\
class Base:
    def __init__(self, n: int) -> None:
        self.n = n


class A(Base):
    def label(self) -> str:
        return "a" + str(self.n)


class B(Base):
    def label(self) -> str:
        return "b" + str(self.n)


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
        attempts, self.bodies = [int(n) for n in done.stdout.split()]
        return attempts, out.read_text()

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

    def test_a_declined_attempt_takes_back_size_0_instances(self):
        # (two instances of one class method, each retained with size 0: taking back the second
        # raised KeyError)
        self.same((ROOT / "tests/programs/inference/dynany_decline_size0_instances.py").read_text())

    def test_back_out_takes_back_what_the_body_made(self):
        # (registries that a body adds to and counters it moves, which the compile again makes
        # anew: an entry left behind would stop it making a reflection record, a dispatcher, an
        # adapter, a dynamic local or an inherited method's own body again, or void a narrowed
        # attribute by a discarded store, or keep a dry run's types: dynamic.py's dyn_memo)
        sys.path.insert(0, str(ROOT))
        from src.pystachy_compiler.dynamic import gen_tried_back
        from src.pystachy_compiler.gen import Gen
        from src.pystachy_compiler.frames import DMemo
        from src.pystachy_compiler.syntax import Node

        class Method:
            pending = False

        g = Gen()
        g.reflrecs["@pys.refl.c.Kept"] = None
        g.dynwide["@f.kept"] = {"a": True}
        g.path_stamp("akept")
        t = g.tried()
        kept = (dict(g.reflrecs), dict(g.pstamps), {k: dict(v) for k, v in g.dynwide.items()}, g.pseq, g.pcall,
                g.soft, g.mcall, g.ngenexp, g.fieldnames, g.ncv, g.exctree, g.declflag, dict(g.ntdflts))
        g.reflrecs["@pys.refl.c.Made"] = None
        g.dispatchers["Made.m()"] = None
        g.gidbox["made"] = "int"
        g.ncand["made"] = True
        g.aliases["Made"] = "typing.Made"
        g.bsub["Made"] = "list[int]"
        g.dynfuncs.append("fn[f:made]")
        g.dynfnt["fn[f:made]"] = "@dtf.0"
        for registry in (g.genreads, g.ocmp, g.one, g.xobj, g.hcls, g.xcls, g.xctors, g.xvals, g.xmods, g.xtypes):
            registry["Made"] = True
        g.xsigs["made"] = 0
        g.adapters["fn[f:made] callable[None]"] = "@cv.0"
        g.ncv += 1
        g.wide["@f.made%t1"] = True
        g.dynrets["@f.made"] = "made() returns both int and Any"
        g.dynrline["@f.made"] = 1
        g.dynseen["@f.made"] = True
        g.dynwide["@f.kept"]["b"] = True
        g.dynwlog.append("@f.kept\x00b")
        g.dynwide["@f.made"] = {"c": True}
        g.dynwlog.append("@f.made\x00c")
        # (made once and then reused: the exception classes' table, decline's flag and a
        # namedtuple's defaults, whose constant or global the back-out takes back)
        g.exctree = "@s.0"
        g.declflag = True
        g.ntdflts["Made"] = "dict[str,int]"
        g.vnodes.append(None)
        g.vowned["0"] = None
        g.path_stamp("akept")
        g.path_stamp("amade")
        g.path_void()
        g.soft = Node("list", "", 1)
        g.mcall = Node("call", "", 1)
        g.ngenexp += 1
        g.fieldnames = True
        method = Method()
        g.materialized.append(method)
        g.dmemo.append(DMemo(Node("list", "", 1)))
        gen_tried_back(g, t)
        self.assertEqual(g.dmemo, [])
        self.assertEqual((dict(g.reflrecs), dict(g.pstamps), g.dynwide, g.pseq, g.pcall, g.soft, g.mcall, g.ngenexp,
                          g.fieldnames, g.ncv, g.exctree, g.declflag, g.ntdflts), kept)
        self.assertEqual((g.dispatchers, g.gidbox, g.ncand, g.aliases, g.bsub, g.adapters, g.wide, g.dynrets, g.dynrline,
                          g.dynseen, g.dynwlog, g.vnodes, g.vowned, g.materialized), ({}, {}, {}, {}, {}, {}, {}, {}, {}, {}, [], [], {}, []))
        self.assertEqual((g.dynfuncs, g.dynfnt, g.genreads, g.ocmp, g.one, g.xobj, g.hcls, g.xcls, g.xctors, g.xvals, g.xmods,
                          g.xsigs, g.xtypes), ([], {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}))
        self.assertTrue(method.pending)

    def test_back_out_takes_back_record_writes(self):
        # (a def or class statement's writes into function and class records, and a call's
        # numeric proof of another function, through the logged setters: tried_back gives them back)
        sys.path.insert(0, str(ROOT))
        from src.pystachy_compiler.dynamic import gen_tried_back
        from src.pystachy_compiler.gen import Gen
        from src.pystachy_compiler.ir import Data, Val
        from src.pystachy_compiler.symbols import ClassInfo, FnInfo
        from src.pystachy_compiler.syntax import Node

        g = Gen()
        f = FnInfo("f", "@f", Node("def", "f", 1), "")
        f.ptypes = ["int"]
        f.dtypes = [""]
        f.dglob = [""]
        ci = ClassInfo("C", Node("class", "C", 1))
        ci.fglob["kept"] = "@d.c.C.kept"
        ci.ftypes["x"] = "?None"
        g.pending["@f.0"] = True
        t = g.tried()
        g.set_param(f, "ptypes", 0, "float")
        g.set_param(f, "dtypes", 0, "list[int]")
        g.set_param(f, "dglob", 0, "@d.f.x")
        g.set_fglob(ci, "kept", "@d.c.B.kept")
        g.set_fglob(ci, "made", "@d.c.C.made")
        g.set_pending("@f.0", False)
        g.set_pending("@d.c.C.made", True)
        g.set_ftype(ci, "x", "int")
        f.lastikey = "kept"
        g.set_lastikey(f, "made")
        d = Data("record", "@pys.refl.c.C")
        d.refs = ["a", "b", "c", "null", "null"]
        d.items = [Val("0", "int"), Val("0", "int"), Val("0", "int")]
        g.set_refl(d, 3, "@pys.refl.c.C.names", 1, Val("2", "int"))
        f.scalar_only = True
        g.scalog_f.append(f)
        g.scalog_old.append(0)
        gen_tried_back(g, t)
        self.assertEqual((f.ptypes, f.dtypes, f.dglob, ci.fglob, ci.ftypes, g.pending, f.scalar_only, f.lastikey),
                         (["int"], [""], [""], {"kept": "@d.c.C.kept"}, {"x": "?None"}, {"@f.0": True}, False, "kept"))
        self.assertEqual((d.refs[3], d.items[1].v), ("null", "0"))

    def test_facts_are_read_through_accessors(self):
        # (what earlier passes decided, Gen.xnot, xwant and final, is read only through
        # is_declined, is_wanted and last_pass, as Gen.hints is through hint and the others
        # (test_local_join_retry.HintReadsTests), so that the code that reads a fact can be
        # found: #1804. Their writers are named here too)
        import ast
        allowed = {"xnot": {"gen_is_declined", "gen_declined_at"},
                   "xwant": {"gen_is_wanted", "gen_wanted_at"},
                   "final": {"gen_last_pass", "gen_discover_again"}}
        found = []
        for path in sorted((ROOT / "src/pystachy_compiler").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            # (the module functions that take the generator as self, and Gen's methods)
            fns = [fn for fn in tree.body if isinstance(fn, ast.FunctionDef) and len(fn.args.args) > 0 and fn.args.args[0].arg == "self"]
            for cls in tree.body:
                if isinstance(cls, ast.ClassDef) and cls.name == "Gen":
                    fns += [fn for fn in cls.body if isinstance(fn, ast.FunctionDef) and fn.name != "__init__"]
            for fn in fns:
                for node in ast.walk(fn):
                    if (isinstance(node, ast.Attribute) and node.attr in allowed and isinstance(node.value, ast.Name)
                            and node.value.id == "self" and fn.name not in allowed[node.attr]):
                        found.append(f"{path.name}:{node.lineno} {node.attr} in {fn.name}")
        self.assertEqual(found, [])

    def test_fact_reads_are_noted_while_normalizing(self):
        # (code that reads or adds to a fact other than a join's hint calls Gen.fact_read with its
        # field: one read while normalizing keeps prepare from taking mark A, which would start
        # rounds from what normalizing made of the fact as it was (#1908). A join's hint is read
        # through hint and the others, whose log of first reads prepare checks instead)
        import ast
        # (the facts: what driver.attempt_gen gives a Gen from the record of facts, so that a new
        # one is held to this too, but a join's hint and the identity choices, which the driver
        # compares with those at the mark)
        driver = (ROOT / "src/pystachy_compiler/driver.py").read_text(encoding="utf-8")
        [given] = [fn for fn in ast.parse(driver).body if isinstance(fn, ast.FunctionDef) and fn.name == "attempt_gen"]
        facts = {t.attr for st in given.body if isinstance(st, ast.Assign) for t in st.targets
                 if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "g"
                 and any(isinstance(n, ast.Name) and n.id == "facts" for n in ast.walk(st.value))}
        for compared in ("idfull", "idtry"):
            self.assertIn(f"around.{compared} != facts.{compared}", driver)
        facts -= {"hints", "idfull", "idtry"}
        self.assertLessEqual({"xnot", "xwant", "final", "hierarchies", "tlate", "clsany"}, facts)
        found = []
        readers = 0
        for path in sorted((ROOT / "src/pystachy_compiler").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            fns = [fn for fn in tree.body if isinstance(fn, ast.FunctionDef) and len(fn.args.args) > 0 and fn.args.args[0].arg == "self"]
            for cls in tree.body:
                if isinstance(cls, ast.ClassDef) and cls.name == "Gen":
                    fns += [fn for fn in cls.body if isinstance(fn, ast.FunctionDef) and fn.name != "__init__"]
            for fn in fns:
                read = {node.attr for node in ast.walk(fn) if isinstance(node, ast.Attribute) and node.attr in facts
                        and isinstance(node.value, ast.Name) and node.value.id == "self" and not isinstance(node.ctx, ast.Store)}
                noted = {call.args[0].value for call in ast.walk(fn) if isinstance(call, ast.Call)
                         and isinstance(call.func, ast.Attribute) and call.func.attr == "fact_read"
                         and isinstance(call.func.value, ast.Name) and call.func.value.id == "self"
                         and len(call.args) == 1 and isinstance(call.args[0], ast.Constant)}
                readers += 1 if len(read) > 0 else 0
                found += [f"{path.name}:{fn.lineno} {fn.name} reads {f}" for f in sorted(read - noted)]
        self.assertEqual(found, [])
        self.assertGreater(readers, 15)

    def test_records_are_written_through_logged_setters(self):
        # (an element of a function's ptypes, dtypes or dglob, a class's fglob or Gen.pending that
        # code changes in place, outside the declarations that build the record fresh, must be
        # logged for tried_back: Gen.set_param, set_fglob, set_pending)
        import ast
        fields = {"ptypes", "dtypes", "dglob", "fglob"}
        setters = {"gen_set_param", "gen_set_fglob", "gen_set_pending", "gen_tried_back"}
        builders = {"gen_declare_fn", "gen_class_fields", "gen_synth", "gen_adapter", "gen_adapter_ret",
                    "gen_dispatch_call", "gen_new_closure", "gen_specialize"}
        reads = {"get", "items", "keys", "values", "index", "copy", "count"}
        found = []
        for path in sorted((ROOT / "src/pystachy_compiler").glob("*.py")):
            for fn in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not isinstance(fn, ast.FunctionDef) or fn.name in setters or fn.name in builders:
                    continue
                for node in ast.walk(fn):
                    targets = node.targets if isinstance(node, (ast.Assign, ast.Delete)) else []
                    if isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                        targets = [node.target]
                    for target in targets:
                        if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Attribute):
                            owner = target.value
                            if owner.attr in fields or (owner.attr == "pending" and isinstance(owner.value, ast.Name) and owner.value.id == "self"):
                                found.append(f"{path.name}:{node.lineno} in {fn.name}")
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr not in reads:
                        owner = node.func.value
                        if isinstance(owner, ast.Attribute) and (owner.attr in fields or owner.attr == "pending"):
                            found.append(f"{path.name}:{node.lineno} in {fn.name}")
        self.assertEqual(found, [])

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

    def test_corpus_narrowings_match_restarts(self):
        # (a function whose error asks for the narrowings of its isinstance() tests of class
        # tuples is compiled again with them where it started, Gen.wanted_at: the IR of the
        # passes it replaces, one per function, in one attempt)
        for name in ["tests/programs/classes/isinstance_class_tuples.py",
                     "tests/programs/classes/dynany_isinstance_class_tuples.py",
                     "tests/programs/classes/isinstance_class_tuples_eq.py"]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                here, ir = self.compile(ROOT / name, "here", directory)
                restarts, legacy = self.compile(ROOT / name, "unwanted", directory)
                self.assertEqual(here, 1)
                self.assertGreater(restarts, 1)
                self.assertEqual(ir, legacy)


    def test_narrowings_in_nested_functions_compile_no_more_bodies(self):
        # (#767, #781: functions nested d deep, each of whose isinstance() tests of class tuples
        # needs its narrowing, the innermost first. Each is compiled again where it started, and
        # with it the functions it holds: no more function bodies than the d restarts it replaces)
        for depth in [2, 4, 6]:
            lines = ["if isinstance(x, (A, B)):", "    return x.label()", "return '-'"]
            for i in range(depth - 1, -1, -1):
                lines = [f"def f{i}(x: Base) -> str:"] + ["    " + line for line in lines]
                if i > 0:
                    lines += [f"s = f{i}(x)", "if isinstance(x, (A, B)):", "    return x.label() + s", "return s"]
            source = NESTED + "\n".join(lines) + "\n\n\nprint(f0(A(1)), f0(B(2)), f0(Base(3)))\n"
            with self.subTest(depth=depth), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "case.py"
                path.write_text(source)
                here, ir = self.compile(path, "here", directory)
                bodies = self.bodies
                restarts, legacy = self.compile(path, "unwanted", directory)
                self.assertEqual((here, restarts), (1, depth + 1))
                self.assertLessEqual(bodies, self.bodies)
                self.assertEqual(ir, legacy)


if __name__ == "__main__":
    unittest.main()
