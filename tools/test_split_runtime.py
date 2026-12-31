"""tools/split_runtime.py: the parts of runtime.py are what it writes, it gives the single file back,
and its check fails on each way that the parts and its table can disagree."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import split_runtime as split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pystachy_compiler.runtime_parts import runtime_parts  # noqa: E402


class Tree(unittest.TestCase):
    def setUp(self):
        self.files = split.read_tree(ROOT)

    def test_the_tree_agrees_with_the_table(self):
        self.assertEqual(split.check(ROOT), [])
        self.assertEqual(split.manifest_parts(self.files["runtime.py"], "runtime.py"), [name for name, _, _ in split.PARTS])
        # (the compiler's reading of runtime.py's lines, src/pystachy_compiler/runtime_parts.py)
        self.assertEqual(runtime_parts(self.files["runtime.py"]), [f"runtime_py/{name}.py" for name, _, _ in split.PARTS])

    def test_splitting_the_joined_file_gives_the_tree(self):
        # (so each part is what the script writes from the single file, and replaying the split on a
        # newer single file gives the parts that the merge would have)
        self.assertEqual(split.split_text(split.join_files(self.files)), self.files)

    def test_the_join_holds_each_part_verbatim_in_order(self):
        joined = split.join_files(self.files)
        at = joined.index("\n# ---------- ")
        for name, _, titles in split.PARTS:
            head, body = split.split_part(self.files[f"runtime_py/{name}.py"], name)
            self.assertTrue(joined.startswith(body, at + 1), name)
            self.assertEqual([t for _, t in split.section_lines(body)], titles)
            self.assertNotIn("# ----------", head)
            at += len(body) + 2
        self.assertEqual(at, len(joined) + 1)

    def test_each_part_is_small(self):
        for path, text in self.files.items():
            self.assertLess(len(text.encode("latin-1")), 200000, path)


class Fixture(unittest.TestCase):
    """A copy of runtime.py and its parts, which each test changes."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        shutil.copy(ROOT / "runtime.py", self.root / "runtime.py")
        shutil.copytree(ROOT / "runtime_py", self.root / "runtime_py", ignore=shutil.ignore_patterns("__pycache__"))

    def path(self, name):
        return self.root / "runtime_py" / f"{name}.py"

    def replace(self, path, old, new):
        text = path.read_text(encoding="latin-1")
        self.assertEqual(text.count(old), 1, old)
        path.write_text(text.replace(old, new), encoding="latin-1")

    def test_a_missing_import_of_another_part_fails_until_fixed(self):
        text = self.path("strs").read_text(encoding="latin-1")
        line = next(x for x in text.split("\n") if x.startswith("from runtime_py.") and "(" not in x)
        self.replace(self.path("strs"), line + "\n", "")
        problems = split.check(self.root)
        self.assertEqual(problems, ["runtime_py/strs.py: its header (docstring and imports) is not what --fix writes"])
        self.assertEqual(split.main(["--fix", str(self.root)]), 0)
        self.assertEqual(split.check(self.root), [])
        self.assertEqual(self.path("strs").read_text(encoding="latin-1"), text)

    def test_an_import_from_the_wrong_part_fails(self):
        text = self.path("strs").read_text(encoding="latin-1")
        line = next(x for x in text.split("\n") if x.startswith("from runtime_py.") and "(" not in x)
        self.replace(self.path("strs"), line, line.replace("from runtime_py.", "from runtime_py.x", 1))
        self.assertEqual(len(split.check(self.root)), 1)

    def test_a_section_out_of_its_part_fails(self):
        self.replace(self.path("sets"), "# ---------- sets: CPython's table (runtime.c's Set) ----------",
                     "# ---------- sets: another title ----------")
        problems = split.check(self.root)
        self.assertEqual(len(problems), 1)
        self.assertIn("runtime_py/sets.py: sections", problems[0])
        self.assertNotEqual(split.main(["--fix", str(self.root)]), 0)

    def test_a_file_that_runtime_py_does_not_name_fails(self):
        (self.root / "runtime_py" / "stray.py").write_text("def pys_stray() -> int: ...\n")
        self.assertEqual(split.check(self.root), ["runtime_py/stray.py is no part of PARTS (the compiler would not read it)"])

    def test_parts_out_of_order_fail(self):
        self.replace(self.root / "runtime.py", "from runtime_py.sets import *\nfrom runtime_py.dicts import *\n",
                     "from runtime_py.dicts import *\nfrom runtime_py.sets import *\n")
        self.assertIn("runtime.py does not include PARTS's parts, in order", split.check(self.root))

    def test_a_missing_part_fails(self):
        self.path("dicts").unlink()
        with self.assertRaisesRegex(split.SplitError, "runtime_py/dicts.py, which is missing"):
            split.check(self.root)

    def test_a_name_defined_in_two_parts_fails(self):
        with open(self.path("strs"), "a", encoding="latin-1") as f:
            f.write("\n\ndef pys_m_degrees(x: float) -> float:\n    return x\n")
        self.assertIn("pys_m_degrees is defined twice: in scalars and in strs", split.check(self.root))

    def test_a_part_named_as_a_standard_library_module_fails(self):
        # (numbers is one: a script run from inside runtime_py/ would import the part instead)
        parts = list(split.PARTS)
        try:
            split.PARTS[0] = ("numbers",) + split.PARTS[0][1:]
            self.assertIn("PARTS: 'numbers' is a standard-library module's name, which a part would hide where runtime_py/ is on sys.path",
                          split.check(self.root))
            split.PARTS.append(split.PARTS[1])
            self.assertIn("PARTS: the part 'text' is given twice", split.table_problems())
        finally:
            split.PARTS[:] = parts
        self.assertEqual(split.table_problems(), [])
        self.assertFalse({name for name, _, _ in split.PARTS} & sys.stdlib_module_names)

    def test_the_split_of_the_joined_file_writes_the_tree(self):
        joined = split.join_files(split.read_tree(self.root))
        shutil.rmtree(self.root / "runtime_py")
        (self.root / "runtime.py").write_text(joined, encoding="latin-1")
        self.assertEqual(split.main([str(self.root)]), 0)
        self.assertEqual(split.read_tree(self.root), split.read_tree(ROOT))
        self.assertNotEqual(split.main([str(self.root)]), 0)  # (runtime.py names parts already)

    def test_the_split_fails_on_a_section_that_the_table_lacks(self):
        joined = split.join_files(split.read_tree(self.root))
        old = "# ---------- dict hashing ----------"
        self.assertEqual(joined.count(old), 1)
        shutil.rmtree(self.root / "runtime_py")
        (self.root / "runtime.py").write_text(joined.replace(old, "# ---------- str hashing ----------"), encoding="latin-1")
        with self.assertRaisesRegex(split.SplitError, "not in PARTS: 'str hashing'.*missing: 'dict hashing'"):
            split.split_text((self.root / "runtime.py").read_text(encoding="latin-1"))

    def test_whole_runtime_reads_a_single_file_as_it_is(self):
        single = self.root / "single" / "runtime.py"
        single.parent.mkdir()
        single.write_text("def pys_probe() -> int:\n    return 1\n")
        self.assertEqual(split.whole_runtime(single), "def pys_probe() -> int:\n    return 1\n")
        self.assertEqual(split.runtime_paths(single), [str(single)])
        self.assertEqual(len(split.runtime_paths(self.root)), 1 + len(split.PARTS))
        self.assertTrue(all(os.path.isfile(p) for p in split.runtime_paths(self.root)))


if __name__ == "__main__":
    unittest.main()
