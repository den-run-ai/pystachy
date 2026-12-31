"""runtime.py's parts (src/pystachy_compiler/runtime_parts.py, Loader.include_parts): the compiler
reads them as one module, with the IR of the single file they were split from; a diagnostic names the
part and its line; a part that is missing, malformed or named otherwise fails clearly; and every
file of the runtime is in the cached runtime's identity (driver.runtime_sources)."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pystachy_compiler.driver import RTPARTS, runtime_ir, runtime_parts_ir, runtime_sources
from src.pystachy_compiler.runtime_parts import runtime_files, runtime_parts

ROOT = Path(__file__).resolve().parent.parent
HEAD = '"""A runtime of two parts."""\n'
FIRST = '''"""The first part."""
import _rt

from runtime_py.second import pys_probe_twice


def pys_probe_once(n: int) -> int:
    return n + 1


def pys_probe_both(n: int) -> int:
    return pys_probe_twice(n) + _rt.wrap_add(n, 1)
'''
SECOND = '''"""The second part."""
from runtime_py.first import pys_probe_once


def pys_probe_twice(n: int) -> int:
    return pys_probe_once(pys_probe_once(n))
'''
# the single file the two parts were split from
SINGLE = HEAD + "import _rt\n\n\n" + FIRST[FIRST.index("def "):] + "\n\n" + SECOND[SECOND.index("def "):]


class Parts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.write("runtime.py", HEAD + "from runtime_py.first import *\nfrom runtime_py.second import *\n")
        self.write("runtime_py/first.py", FIRST)
        self.write("runtime_py/second.py", SECOND)
        self.write("single/runtime.py", SINGLE)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def rt(self, name="runtime.py", env=None):
        # pystachy rt NAME, by the CPython-hosted compiler: (status, IR, diagnostics)
        out = self.root / "out.ll"
        r = subprocess.run([sys.executable, str(ROOT / "pystachy.py"), "rt", str(self.root / name), "-o", str(out)],
                           capture_output=True, text=True, cwd=ROOT, env=dict(os.environ, **(env or {})), timeout=300)
        return r.returncode, out.read_text(encoding="latin-1") if r.returncode == 0 else "", r.stderr

    def test_the_parts_compile_as_the_single_file(self):
        parts = runtime_ir(str(self.root / "runtime.py"), (self.root / "runtime.py").read_text(), False)
        single = runtime_ir(str(self.root / "single/runtime.py"), SINGLE, False)
        self.assertIn("define i64 @pys_probe_both(", parts)
        self.assertEqual(parts, single)

    def test_the_driver_texts_are_compiled_not_the_files(self):
        # (the cached runtime is built from the bytes hashed: a part edited after it was read is not
        # read again)
        path = str(self.root / "runtime.py")
        changed = SECOND.replace("pys_probe_once(pys_probe_once(n))", "pys_probe_once(n) * 3")
        ir = runtime_parts_ir(path, (self.root / "runtime.py").read_text(), False,
                              {str(self.root / "runtime_py/second.py"): changed})
        self.assertIn("mul", ir.split("define i64 @pys_probe_twice(", 1)[1].split("\n}\n", 1)[0])

    def test_a_diagnostic_names_the_part_and_its_line(self):
        self.write("runtime_py/second.py", SECOND + "\n\ndef pys_probe_bad() -> int:\n    return undefined_probe\n")
        status, _, err = self.rt()
        line = (SECOND + "\n\ndef pys_probe_bad() -> int:\n").count("\n") + 1
        self.assertEqual(status, 1)
        self.assertIn(f"runtime_py/second.py:{line}: error: name 'undefined_probe' is not defined", err)

    def test_line_tables_name_each_part(self):
        status, ir, err = self.rt(env={"PYSTACHY_DEBUG_LINES": "1"})
        self.assertEqual((status, err), (0, ""))
        files = {}
        for l in ir.split("\n"):
            if "= !DIFile(filename: " in l:
                files[l.split(" = ", 1)[0]] = l.split('filename: "', 1)[1].split('"', 1)[0]
        self.assertEqual(sorted(files.values()), sorted(str(self.root / p) for p in ("runtime.py", "runtime_py/first.py", "runtime_py/second.py")))
        line = SECOND[: SECOND.index("def pys_probe_twice")].count("\n") + 1
        scope = ir.split('DISubprogram(name: "pys_probe_twice", linkageName: "pys_probe_twice", scope: ', 1)[1].split(",", 1)[0]
        self.assertEqual(files[scope], str(self.root / "runtime_py/second.py"))
        self.assertIn(f'linkageName: "pys_probe_twice", scope: {scope}, file: {scope}, line: {line},', ir)

    def test_a_missing_part_fails_naming_it(self):
        (self.root / "runtime_py/second.py").unlink()
        status, _, err = self.rt()
        self.assertEqual(status, 1)
        self.assertIn("runtime.py:3: error: cannot read " + str(self.root / "runtime_py/second.py") + ", a part of the runtime that runtime.py names", err)

    def test_a_part_does_not_name_parts(self):
        self.write("runtime_py/second.py", SECOND.replace("from runtime_py.first import pys_probe_once", "from runtime_py.first import *"))
        status, _, err = self.rt()
        self.assertEqual(status, 1)
        self.assertIn("runtime_py/second.py:2: error: only runtime.py names the parts of the runtime", err)

    def test_a_part_imports_only_from_parts_that_runtime_py_names(self):
        self.write("runtime_py/second.py", SECOND.replace("from runtime_py.first import pys_probe_once",
                                                          "from runtime_py.first import pys_probe_once\nfrom runtime_py.third import pys_probe_thrice"))
        status, _, err = self.rt()
        self.assertEqual(status, 1)
        self.assertIn("runtime_py/second.py:3: error: runtime_py.third is no part that runtime.py names", err)

    def test_parts_are_found_beside_runtime_py_alone(self):
        # (not on PYSTACHY_PATH, nor in the current directory: a part there is not read)
        (self.root / "runtime_py/second.py").rename(self.root / "elsewhere.py")
        other = self.root / "path"
        (other / "runtime_py").mkdir(parents=True)
        (other / "runtime_py/second.py").write_text(SECOND, encoding="utf-8")
        status, _, err = self.rt(env={"PYSTACHY_PATH": str(other)})
        self.assertEqual(status, 1)
        self.assertIn("cannot read " + str(self.root / "runtime_py/second.py"), err)

    def test_runtime_py_names_a_part_in_a_line_of_its_own(self):
        for text in (HEAD + "from runtime_py.first import *  # the first\nfrom runtime_py.second import *\n",
                     HEAD + "from runtime_py.first import pys_probe_once\nfrom runtime_py.second import *\n"):
            with self.subTest(text=text):
                self.write("runtime.py", text)
                status, _, err = self.rt()
                self.assertEqual(status, 1)
                self.assertIn("runtime.py:2: error: runtime.py names each part in a line of its own", err)

    def test_runtime_parts_reads_the_lines(self):
        self.assertEqual(runtime_parts("x\r\nfrom runtime_py.a import *\r\nfrom runtime_py.b_2 import *\n"),
                         ["runtime_py/a.py", "runtime_py/b_2.py"])
        self.assertEqual(runtime_parts("from runtime_py.a.b import *\nfrom runtime_py.9 import *\nfrom runtime_py.a import x\n"), [])
        self.assertEqual(runtime_files("home/runtime.py", "from runtime_py.a import *\n"), ["home/runtime.py", "home/runtime_py/a.py"])
        self.assertEqual(runtime_files("runtime.py", "def pys_f() -> int: ...\n"), ["runtime.py"])


class Identity(unittest.TestCase):
    """The driver's own sources of the cached runtime's key, for a home with the checkout's runtime.py
    and parts, as tests/cache.sh edits them (the same size, the mtime set back) but with no program
    run: an edit of runtime.py or of any part it names changes them, and one of a file in runtime_py/
    that it does not name changes nothing (the negative control: such a file is no part of the key,
    as a part left out of runtime_sources would not be)."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        shutil.copy(ROOT / "runtime.py", self.home / "runtime.py")
        shutil.copytree(ROOT / "runtime_py", self.home / "runtime_py", ignore=shutil.ignore_patterns("__pycache__"))
        (self.home / "runtime_py/unnamed.py").write_text('"""Not a part of the runtime: runtime.py does not name it."""\n')
        self.past = time.time() - 60  # (settled, so that the driver's memo of hashes keeps them)
        for path in self.home.rglob("*.py"):
            os.utime(path, (self.past, self.past))
        self.memo = {}

    def hashes(self):
        return [h for _, h in runtime_sources(str(self.home), self.memo, time.time(), False)]

    def edited(self, name):
        # the sources' hashes with name edited, the same size and its mtime set back; then put back
        path = self.home / name
        original = path.read_bytes()
        self.assertIn(b" part ", original.split(b"\n", 1)[0], name)
        try:
            path.write_bytes(original.replace(b" part ", b" PART ", 1))
            os.utime(path, (self.past, self.past))
            return self.hashes()
        finally:
            path.write_bytes(original)
            os.utime(path, (self.past, self.past))

    def test_every_named_file_is_in_the_identity_and_no_other(self):
        names = ["runtime.py"] + runtime_parts((self.home / "runtime.py").read_text(encoding="latin-1"))
        self.assertEqual(len(names), 1 + len(os.listdir(ROOT / "runtime_py")) - ("__pycache__" in os.listdir(ROOT / "runtime_py")))
        base = self.hashes()
        # (runtime.c and the files it includes are absent here: two empty hashes stand for them)
        self.assertEqual(len(base), 1 + len(RTPARTS) + len(names))
        self.assertTrue(all(h != "" for h in base[1 + len(RTPARTS):]))
        self.assertEqual(self.hashes(), base)
        for name in names:
            with self.subTest(name=name):
                self.assertNotEqual(self.edited(name), base)
                self.assertEqual(self.hashes(), base)
        self.assertEqual(self.edited("runtime_py/unnamed.py"), base)


if __name__ == "__main__":
    unittest.main()
