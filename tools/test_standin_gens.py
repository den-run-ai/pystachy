"""specs.STANDIN_GENS lists every generator function of lib whose objects stand in for CPython's.

In a program that uses dynamic Any, type() of a generator that one of these functions makes is the
class CPython gives the object it stands in for (docs/dynamic-any.md#supported-iterators-and-consumers).
A generator function that one of these files adds and the table leaves out would make type() say
generator again, silently; one that only another generator delegates to is listed in INNER.
"""
import ast
import itertools
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pystachy_compiler.specs import STANDIN_GENS, STANDIN_TYPES  # noqa: E402

# generator functions whose objects no function of the file returns: another generator yields
# from them
INNER = {"_pystachy_itertools.py": {"_accumulate_bools"}}

# the C types of the stand-ins that are no itertools class, by STANDIN_TYPES' name
OTHERS = {
    "bytearray_iterator": type(iter(bytearray())),
    "dict_keyiterator": type(iter(types.MappingProxyType({}))),
    "dict_reversekeyiterator": type(reversed(types.MappingProxyType({}))),
    "reversed": reversed,
}


def generator_functions(source: str) -> set[str]:
    # the qualified names (gen_name's: Class.method) of the functions in source whose own body
    # yields
    found: set[str] = set()

    def walk(node: ast.AST, prefix: str) -> None:
        for n in ast.iter_child_nodes(node):
            if isinstance(n, ast.ClassDef):
                walk(n, prefix + n.name + ".")
            elif isinstance(n, ast.FunctionDef):
                own = [s for s in n.body if not isinstance(s, (ast.FunctionDef, ast.ClassDef))]
                if any(isinstance(m, (ast.Yield, ast.YieldFrom)) for s in own for m in ast.walk(s)):
                    found.add(prefix + n.name)
                walk(n, prefix + n.name + ".<locals>.")

    walk(ast.parse(source), "")
    return found


class StandinGensTests(unittest.TestCase):
    def test_every_generator_function_is_listed(self):
        for file, fns in STANDIN_GENS.items():
            gens = generator_functions((ROOT / "lib" / file).read_text())
            inner = INNER.get(file, set())
            self.assertEqual(sorted(gens - inner), sorted(fns), file)
            self.assertEqual(inner & set(fns), set(), file)

    def test_types_are_sorted_and_used(self):
        used = {t for fns in STANDIN_GENS.values() for t in fns.values()}
        self.assertEqual(STANDIN_TYPES, sorted(used))

    def test_types_are_cpythons(self):
        for name in STANDIN_TYPES:
            if name.startswith("itertools."):
                c = getattr(itertools, name.split(".", 1)[1], None)
                if c is None:
                    # (a class itertools does not export: groupby's groups)
                    c = type(next(itertools.groupby("a"))[1])
            else:
                c = OTHERS[name]
            self.assertIsInstance(c, type, name)
            self.assertEqual(c.__name__, name.rsplit(".", 1)[-1], name)
            self.assertEqual(c.__module__, name.split(".", 1)[0] if "." in name else "builtins", name)


if __name__ == "__main__":
    unittest.main()
