"""A backed-out function body leaves nothing behind (tools/compiler_state_backout.py, #1857).

Gen.declined_at compiles a body again after backing it out with Gen.tried_back. These programs'
bodies first make state that is made once and then reused (the exception classes' table, the
default values' globals of a library's functions, decline's flag, a namedtuple's defaults, a
reflection record's name table) or compile a callee whose declaration the back-out must give
back: backed out and compiled again, each must compile as before. The negative control, which
takes back only the frame, must be caught.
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


if __name__ == "__main__":
    unittest.main()
