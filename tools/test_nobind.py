"""specs.NOBIND against CPython: lib/'s module-level functions whose CPython counterpart never
binds to an object it is read through (it has no __get__: a builtin function, a class, a
method-wrapper). A function stored as a class attribute and read through an instance binds in
Pystachy unless it is listed there (or its module is a stand-in for a C module, specs.STANDINS),
so a stand-in added or removed without updating NOBIND would bind where CPython does not, or
the reverse (#2117). Needs the CPython of .python-version, as check-recordings does."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.pystachy_compiler import specs  # noqa: E402

# Run with -I from an empty directory, so that only CPython's own modules import: lib/'s
# files are read as text, never imported.
SCAN = r'''
import ast, contextlib, importlib, io, json, os, sys
lib = sys.argv[1]
checked, nobind, modules = [], [], []
for root, dirs, files in os.walk(lib):
    dirs.sort()
    for fn in sorted(files):
        if not fn.endswith(".py"):
            continue
        path = os.path.join(root, fn)
        rel = os.path.relpath(path, lib)[:-3].replace(os.sep, ".")
        mod = rel[:-len(".__init__")] if rel.endswith(".__init__") else rel
        if mod.split(".")[0] not in sys.stdlib_module_names or mod in ("this", "antigravity"):
            continue
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                m = importlib.import_module(mod)
        except Exception:
            continue
        modules.append(mod)
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and hasattr(m, n.name):
                checked.append(mod + "." + n.name)
                if not hasattr(type(getattr(m, n.name)), "__get__"):
                    nobind.append(mod + "." + n.name)
print(json.dumps({"checked": checked, "nobind": nobind, "modules": modules}))
'''


def scan() -> dict:
    with tempfile.TemporaryDirectory() as d:
        out = subprocess.run([sys.executable, "-I", "-c", SCAN, str(ROOT / "lib")], cwd=d,
                             capture_output=True, text=True, check=True,
                             env={k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
    return json.loads(out.stdout.splitlines()[-1])


@unittest.skipUnless(sys.version_info[:2] == (3, 13), "NOBIND is checked against CPython 3.13")
class NobindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = scan()

    def test_scan_reaches_lib(self):
        # a scan that imported nothing would pass the checks below vacuously
        self.assertGreater(len(self.result["checked"]), 300)
        self.assertTrue("heapq.heappush" in self.result["nobind"])
        self.assertTrue("posixpath.join" in self.result["checked"])
        self.assertFalse("posixpath.join" in self.result["nobind"])

    def test_every_unbindable_counterpart_is_listed(self):
        missing = [k for k in self.result["nobind"]
                   if k not in specs.NOBIND and k[:k.rfind(".")] not in specs.STANDINS]
        self.assertEqual(missing, [], "CPython never binds these; add them to specs.NOBIND")

    def test_every_listed_function_is_unbindable(self):
        # entries of modules that did not import here are left alone rather than called stale
        imported = set(self.result["modules"])
        stale = [k for k in specs.NOBIND
                 if k[:k.rfind(".")] in imported and k not in self.result["nobind"]]
        self.assertEqual(stale, [], "CPython binds these, or lib/ no longer defines them; remove them from specs.NOBIND")

    def test_predicate_reads_the_table(self):
        # qualified names spell a module's dots as $ (curses$ascii$isalnum)
        for k in specs.NOBIND:
            self.assertTrue(specs.builtin_standin(k.replace(".", "$")), k)
        self.assertFalse(specs.builtin_standin("posixpath$join"))
        self.assertFalse(specs.builtin_standin("__main__$heappush"))


# The builtins here (specs.MODFUNCS) whose CPython counterpart is a Python function, with the
# number of parameters it takes where none has a default or is variadic, else -1.
PYSCAN = r'''
import importlib, inspect, json, sys
found = {}
quals = {}
for path in json.loads(sys.argv[1]):
    mod, _, name = path.rpartition(".")
    try:
        o = getattr(importlib.import_module(mod), name)
    except Exception:
        continue
    if inspect.isfunction(o):
        ps = list(inspect.signature(o).parameters.values())
        fixed = all(p.kind == p.POSITIONAL_OR_KEYWORD and p.default is p.empty for p in ps)
        found[path] = len(ps) if fixed else -1
        if o.__qualname__ != name:
            quals[path] = o.__qualname__
print(json.dumps([found, quals]))
'''


@unittest.skipUnless(sys.version_info[:2] == (3, 13), "PYFUNCS is checked against CPython 3.13")
class PyfuncsTests(unittest.TestCase):
    # specs.PYFUNCS: the builtins here that CPython implements in Python bind to an object they
    # are read through as a class attribute, as a def does (posixpath.basename), and others do
    # not (os.path.normpath, posix._path_normpath in CPython 3.13) (#2120)
    def test_table_matches_cpython(self):
        with tempfile.TemporaryDirectory() as d:
            out = subprocess.run([sys.executable, "-I", "-c", PYSCAN, json.dumps(sorted(specs.MODFUNCS))], cwd=d,
                                 capture_output=True, text=True, check=True,
                                 env={k: v for k, v in os.environ.items() if not k.startswith("PYTHON")})
        found, quals = json.loads(out.stdout.splitlines()[-1])
        self.assertTrue("os.path.basename" in found and "os.path.normpath" not in found)
        self.assertEqual(found, specs.PYFUNCS, "update specs.PYFUNCS to CPython's Python functions")
        self.assertEqual(quals, specs.PYQUALNAMES, "update specs.PYQUALNAMES to CPython's qualified names")


if __name__ == "__main__":
    unittest.main()
