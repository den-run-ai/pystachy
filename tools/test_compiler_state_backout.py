"""A backed-out function body or discover leaves nothing behind (tools/compiler_state_backout.py).

Gen.declined_at compiles a body again after backing it out with Gen.tried_back. These programs'
bodies first make state that is made once and then reused (the exception classes' table, the
default values' globals of a library's functions, decline's flag, a namedtuple's defaults, a
reflection record's name table) or compile a callee whose declaration the back-out must give
back: backed out and compiled again, each must compile as before. The negative control, which
takes back only the frame, must be caught.

Gen.discover_again compiles discover again in place where its joins were first read there; it
relies on Gen.round_back restoring everything discover changed (#1804). With --round, every
completed discover is rewound and compiled again: state and IR must match. Its negative control
does not rewind and must be caught.
"""
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/compiler_state_backout.py"

PROGRAMS = ["tests/programs/classes/class_call_none_super_init_args.py",
            "tests/programs/library/lib_collections_namedtuple.py",
            "tests/programs/classes/cmp_notimplemented_tree.py",
            "tests/programs/inference/dynany_bytearray_eq_other.py",
            "tests/programs/exceptions/exit_enum_stored_reflection.py",
            "tests/programs/optional/none_field_relink.py"]
# (one that takes a round in place, one with joins first read while declaring, which restarts,
# one with classes and dynamic Any, a rejection, and ones whose discover makes state that is made
# once: a template instance retained with size 0, the attribute values that a field read as None
# looks for, and the modules that name type[C])
ROUNDS = ["tests/programs/classes/builtin_dict_basic.py",
          "tests/programs/classes/builtin_subclass_storage_callable_contextmanager_int.py",
          "tests/programs/inference/dynany_cmp_alias_fields.py",
          "tests/errors/inference/alias_dict_value.py",
          "tests/programs/classes/template_subclass_class_method.py",
          "tests/programs/classes/template_subclass_imported.py",
          "tests/programs/inference/dynany_class_boxes_module.py"]


def backout(*args):
    return subprocess.run([sys.executable, "-I", str(TOOL)] + list(args), cwd=ROOT, capture_output=True, text=True, timeout=1800)


class Backout(unittest.TestCase):
    def test_backed_out_bodies_compile_the_same(self):
        done = backout("--jobs", "2", *PROGRAMS)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr[-2000:])
        self.assertIn(f"{len(PROGRAMS)} of {len(PROGRAMS)} programs compile the same", done.stdout)

    def test_control_without_tried_back_differs(self):
        done = backout("--control", PROGRAMS[0])
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr[-2000:])
        self.assertIn("DIFF " + PROGRAMS[0], done.stdout)

    def test_rewound_discover_gives_back_its_state(self):
        programs = [p for p in ROUNDS if (ROOT / p).exists()]
        self.assertGreaterEqual(len(programs), 3)
        done = backout("--round", "--state", "--jobs", "2", *programs)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr[-2000:])
        self.assertIn(f"{len(programs)} of {len(programs)} programs compile the same", done.stdout)

    def test_control_without_rewind_differs(self):
        done = backout("--round", "--state", "--control", ROUNDS[0])
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr[-2000:])
        self.assertIn("DIFF " + ROUNDS[0], done.stdout)
        self.assertIn("compiles differ", done.stdout)


if __name__ == "__main__":
    unittest.main()
