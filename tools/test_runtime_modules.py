"""Runtime modules preserve the ABI and compile only captured cache inputs."""
import ast
import contextlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.pystachy_compiler import diagnostics, driver, specs  # noqa: E402


def definitions(ir):
    return dict(re.findall(r"^(define [^\n]*@([^ (]+)\([^\n]*\)[^\n]*\{\n.*?^\})", ir, re.M | re.S))


class RuntimeModules(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pystachy-runtime-modules-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.entry = self.root / "runtime.py"

    def write(self, path, source):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)
        return path

    def compile(self, source, snapshot=None):
        self.entry.write_text(source)
        diagnostics.SRC = str(self.entry)
        # Keep equivalence independent of a developer's optimization settings.
        with patch.dict(os.environ, {"PYSTACHY_DEBUG_LINES": "0", "PYSTACHY_OPT": "", "PYSTACHY_IRCHECK": "1"}):
            return driver.runtime_ir(str(self.entry), source, False, snapshot)

    def rejected(self, source, message, snapshot=None):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit):
            self.compile(source, snapshot)
        self.assertIn(message, stderr.getvalue())
        return stderr.getvalue()

    def test_unreferenced_exports_keep_c_names_and_helpers_keep_module_names(self):
        self.write("part.py", "def helper(x: int) -> int:\n    return x + 3\n"
                   "def pys_probe(x: int) -> int:\n    return helper(x)\n")
        ir = self.compile("import part\n")
        self.assertRegex(ir, r"define i64 @pys_probe\(i64 %a0\)")
        self.assertIn("@f.part$helper", ir)
        self.assertNotIn("@part$pys_probe", ir)
        self.assertNotRegex(ir, r"call void @init\.part")

    def test_every_module_checks_unreferenced_abi_and_module_code(self):
        for source, error in (
            ("def pys_probe(x: bool) -> int:\n    return int(x)\n", "runtime ABI passes bools as int"),
            ("def pys_m_degrees(x: int) -> int:\n    return x\n", "but the compiler calls it as double(double)"),
            ("def pys_m_degrees(x: int) -> int: ...\n", "but the compiler calls it as double(double)"),
            ("value = 12\n", "only functions, imports and docstrings"),
            ("print('never runs')\n", "only functions, imports and docstrings"),
            ("def pys_probe() -> int:\n    global value\n    return 1\n", "cannot use global variables"),
        ):
            with self.subTest(source=source):
                self.write("part.py", source)
                output = self.rejected("import part\n", error)
                self.assertIn("part.py:", output)

    def test_duplicate_export_symbols_fail_before_lowering(self):
        sources = ["def pys_probe(x: int) -> int:\n    return x\n",
                   "def pys_probe(x: int) -> int: ...\n",
                   "def pys_probe(x: float) -> float: ...\n"]
        for first in sources:
            for second in sources:
                with self.subTest(first=first, second=second):
                    self.write("first.py", first)
                    self.write("second.py", second)
                    self.rejected("import first\nimport second\n",
                                  "runtime symbol 'pys_probe' is declared or defined by more than one module")

    def test_modules_can_import_one_external_declaration_owner(self):
        self.write("owner.py", "def pys_probe(x: int) -> int: ...\n")
        self.write("part.py", "from owner import pys_probe\n"
                   "def pys_other(x: int) -> int:\n    return pys_probe(x)\n")
        ir = self.compile("import owner\nimport part\n")
        self.assertEqual(ir.count("declare i64 @pys_probe(i64)"), 1)
        self.assertIn("call i64 @pys_probe", ir)

    def test_snapshot_accepts_trailing_slash_home_and_relative_paths(self):
        body = "def pys_probe(x: int) -> int:\n    return x\n"
        source = "import part\n"
        expected = self.compile(source, {str(self.entry): source, str(self.root / "part.py"): body})
        home = str(self.root) + "/"
        snapshot = {home + "/runtime.py": source, home + "/part.py": body}
        self.assertEqual(driver.runtime_ir(home + "/runtime.py", source, False, snapshot), expected)
        cwd = os.getcwd()
        try:
            os.chdir(self.root)
            self.assertEqual(driver.runtime_ir("runtime.py", source, False,
                                              {"./runtime.py": source, "./part.py": body}), expected)
        finally:
            os.chdir(cwd)

    def test_snapshot_keeps_captured_bytes_after_module_edit_or_removal(self):
        old = "def pys_probe(x: int) -> int:\n    return x + 13\n"
        part = self.write("part.py", old)
        entry = "import part\n"
        snapshot = {str(self.entry): entry, str(part): old}
        before = self.compile(entry, snapshot)
        part.write_text(old.replace("13", "29"))
        self.assertEqual(self.compile(entry, snapshot), before)
        self.assertNotEqual(self.compile(entry), before)
        part.unlink()
        self.assertEqual(self.compile(entry, snapshot), before)

    def test_snapshot_cannot_load_an_unrecorded_module(self):
        self.write("extra.py", "def pys_probe(x: int) -> int:\n    return x\n")
        source = "import extra\n"
        self.rejected(source, "module 'extra' is not supported", {str(self.entry): source})
        self.rejected(source, "module 'extra' is not supported", {})

    def test_function_import_cannot_introduce_runtime_initialization(self):
        self.write("part.py", "def helper(x: int) -> int:\n    return x\n")
        self.rejected("def pys_probe(x: int) -> int:\n    from part import helper\n    return helper(x)\n",
                      "runtime modules must be imported at module level")
        # Builtin imports have no module initializer and were already supported.
        self.assertIn("define double @pys_probe", self.compile(
            "def pys_probe(x: float) -> float:\n    import math\n    return math.sqrt(x)\n"))

    def test_nested_package_imports_use_snapshot_and_report_the_right_source(self):
        entry = "from package.part import pys_probe\n"
        parts = {
            "package/__init__.py": '"""No module initialization."""\n',
            "package/part.py": "from .other import helper\ndef pys_probe(x: int) -> int:\n    return helper(x)\n",
            "package/other.py": "def helper(x: int) -> int:\n    return x + 1\n",
        }
        snapshot = {str(self.entry): entry}
        for name, source in parts.items():
            snapshot[str(self.write(name, source))] = source
        ir = self.compile(entry, snapshot)
        self.assertIn("define i64 @pys_probe", ir)
        del snapshot[str(self.root / "package/other.py")]
        output = self.rejected(entry, "other", snapshot)
        self.assertIn("package/part.py:", output)

    def test_private_primitives_are_restored_after_failed_imported_module(self):
        had = "_rt" in specs.MODULES
        old = specs.MODULES.get("_rt")
        self.write("part.py", "def pys_probe(x: bool) -> int:\n    return int(x)\n")
        self.rejected("import part\n", "runtime ABI passes bools as int")
        self.assertEqual("_rt" in specs.MODULES, had)
        self.assertEqual(specs.MODULES.get("_rt"), old)
        program = self.write("program.py", "import _rt\n")
        checked = subprocess.run([sys.executable, str(ROOT / "pystachy.py"), "ir", str(program)],
                                 capture_output=True, text=True, cwd=ROOT)
        self.assertNotEqual(checked.returncode, 0)
        self.assertIn("_rt", checked.stderr)

    def test_numeric_family_has_the_same_function_bodies_as_one_module(self):
        numeric = (ROOT / "lib/_pystachy_runtime/numeric.py").read_text()
        self.write("lib/_pystachy_runtime/__init__.py", "")
        self.write("lib/_pystachy_runtime/numeric.py", numeric)
        flat = self.compile(numeric)
        modular = self.compile("from _pystachy_runtime.numeric import *\n")
        # The only expected function-body difference is private helper qualification.
        modular = modular.replace("@f._pystachy_runtime$numeric$", "@f.")
        want = {name: body for body, name in definitions(flat).items() if name.startswith(("pys_", "f."))}
        have = {name: body for body, name in definitions(modular).items() if name.startswith(("pys_", "f."))}
        self.assertEqual(len(want), 42)
        self.assertEqual(have, want)

    def test_manifest_names_every_private_runtime_source_once(self):
        actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / "lib/_pystachy_runtime").rglob("*.py")}
        self.assertEqual(set(driver.RTPYPARTS), actual)
        self.assertEqual(len(driver.RTPYPARTS), len(actual))
        ast.parse((ROOT / "lib/_pystachy_runtime/numeric.py").read_text())

    def test_cpython_heap_model_instruments_imported_arithmetic_and_reloads(self):
        with patch.object(sys, "path", [str(ROOT / "tools/rt_cpython")] + sys.path):
            import rt_heap
            # _rt has the same primitive module used by tools/rtcheck.py.
            import _rt  # noqa: F401
        self.write("lib/_pystachy_runtime/__init__.py", "")
        part = self.write("lib/_pystachy_runtime/numeric.py", "import _rt\n@_rt.unchecked\n"
                          "def pys_probe(x: int) -> int:\n    return x * 2\n")
        self.entry.write_text("from _pystachy_runtime.numeric import pys_probe\n")
        runtime = rt_heap.load(str(self.entry), name="runtime_module_test")
        self.addCleanup(sys.modules.pop, "runtime_module_test", None)
        self.assertEqual(runtime.pys_probe(4), 8)
        with self.assertRaises(rt_heap.Fault):
            runtime.pys_probe(1 << 62)
        part.write_text(part.read_text().replace("x * 2", "x * 3"))
        fresh = rt_heap.load(str(self.entry), name="runtime_module_test")
        self.assertEqual(fresh.pys_probe(4), 12)
        self.assertEqual(runtime.pys_probe(4), 8)


if __name__ == "__main__":
    unittest.main()
