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

program.py's gen_admit_program runs admission again in place where it asks for more hierarchies,
after gen_admission_back takes back what it made. With --admit, every completed admission is
taken back and run again: state and IR must match. Its negative control takes nothing back.

driver.compile_program takes a restart that needs no load and changes no identity choice as a
round from mark A, where admission starts: a new Gen that starts from what prepare's normalizing
made (program.py's gen_normal_carry). With --decl, every completed discover goes back to mark A
once: IR and messages must match, and with --state the state at each arrival at mark A must be
the one a restart reaches there. Its negative control starts a round without one product. The
fields gen_normal_carry carries must be the ones that normalizing leaves other than a new Gen
has them: none more over FIELDS, whose programs together make each, and none fewer in any.
Where normalizing reads a fact (READS), prepare takes no mark: the restart normalizes again. Its
negative control (--ungated) takes the mark there all the same, which must differ.
"""
import ast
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

# (admissions that ask for hierarchies, in place: by a main-module class, by a constructor's
# parameter, and by admit_named_hierarchies for pathlib and a template subclass; and programs
# whose admission rewrites syntax, a generic base and a sentinel's annotated assignment, which
# gen_admission_back undoes)
ADMITS = ["tests/programs/classes/constructor_dependency_alias.py",
          "tests/programs/classes/abc_set.py",
          "tests/programs/library/lib_pathlib_subclass.py",
          "tests/programs/classes/template_subclass_imported.py",
          "tests/programs/classes/generic_base_init.py",
          "tests/programs/classes/object_sentinel_params.py"]


# (restarts that are rounds from mark A: a join first read while declaring, a hierarchy that a
# compiled use asks for, a decline, a narrowing, class boxes, and a rejection after a join; and
# one whose identity restart is none)
DECLS = ["tests/programs/classes/builtin_subclass_storage_callable_contextmanager_int.py",
         "tests/programs/classes/constructor_dependency_preuse_alias.py",
         "tests/programs/inference/dynany_cmp_builtin_fields.py",
         "tests/programs/classes/isinstance_class_tuples.py",
         "tests/programs/inference/dynany_class_boxes_module.py",
         "tests/errors/inference/alias_dict_value.py",
         "tests/programs/inference/dynany_identity_inert_internal.py"]
# (normalizing reads the storage join of a recursive alias's Callable, which its restart
# changes: a round from a mark there kept the alias's members as they were, #1908)
READS = "tests/programs/classes/builtin_subclass_storage_callable_recursive_alias.py"
# (programs that together make every product of normalizing: an Iterator[T] base and abstract
# methods, PEP 695 parameters with defaults and aliases, a generator that reads the handled
# exception, namedtuple(), a GenericAlias class, __cause__, functools.wraps's tuples, identity
# hints with a recursive alias, a class generic by its bases alone, and globals bound in branches)
FIELDS = ["tests/programs/classes/iterator_base.py",
          "tests/programs/syntax/syntax_type_params_defaults.py",
          "tests/programs/upstream/upstream_generators_protocol.py",
          "tests/programs/library/lib_collections_namedtuple.py",
          "tests/programs/library/lib_re_annotations.py",
          "tests/programs/exceptions/exc_cause_optional.py",
          "tests/programs/library/lib_functools_wraps.py",
          "tests/programs/inference/dynany_identity_inert_internal.py",
          "tests/errors/classes/template_subclass_typevar.py",
          "tests/programs/syntax/syntax_continuation_dedent.py"]


def body(name, path="src/pystachy_compiler/program.py", cls=""):
    # the statements of def NAME in PATH (of class CLS)
    tree = ast.parse((ROOT / path).read_text())
    if cls != "":
        [tree] = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls]
    [fn] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    return fn.body


def assigned(name, base, path="src/pystachy_compiler/program.py", cls=""):
    # the attributes of BASE that def NAME assigns at its top level, in order
    return [t.attr for st in body(name, path, cls) if isinstance(st, (ast.Assign, ast.AnnAssign))
            for t in (st.targets if isinstance(st, ast.Assign) else [st.target])
            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == base]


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


    def test_taken_back_admission_gives_back_its_state(self):
        programs = [p for p in ADMITS if (ROOT / p).exists()]
        self.assertGreaterEqual(len(programs), 4)
        done = backout("--admit", "--state", "--jobs", "2", *programs)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr[-2000:])
        self.assertIn(f"{len(programs)} of {len(programs)} programs compile the same", done.stdout)

    def test_control_without_admission_back_differs(self):
        done = backout("--admit", "--state", "--control", ADMITS[0])
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr[-2000:])
        self.assertIn("DIFF " + ADMITS[0], done.stdout)
        self.assertIn("state g.classes", done.stdout)

    def test_round_from_mark_a_starts_from_a_restarts_state(self):
        programs = [p for p in DECLS if (ROOT / p).exists()]
        self.assertGreaterEqual(len(programs), 5)
        done = backout("--decl", "--state", "--jobs", "2", *programs)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr[-2000:])
        self.assertIn(f"{len(programs)} of {len(programs)} programs compile the same", done.stdout)

    def test_control_without_a_carried_product_differs(self):
        done = backout("--decl", "--state", "--control", DECLS[0])
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr[-2000:])
        self.assertIn("DIFF " + DECLS[0], done.stdout)
        self.assertIn("compiles differ", done.stdout)
        self.assertIn("state g.opts at arrival 2 at mark A", done.stdout)

    def test_no_mark_where_normalizing_read_a_fact(self):
        done = backout("--decl", "--state", READS)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr[-2000:])
        self.assertIn("1 of 1 programs compile the same (0 discovers sent back to mark A)", done.stdout)

    def test_control_with_a_mark_where_normalizing_read_a_fact_differs(self):
        done = backout("--decl", "--state", "--ungated", READS)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr[-2000:])
        self.assertIn("DIFF " + READS, done.stdout)
        self.assertIn("compiles differ", done.stdout)

    def test_carried_fields_are_the_ones_normalizing_leaves(self):
        # (a field that normalizing leaves and no round carries fails its program: "no round
        # carries it"; one carried that no program makes is named in the last line)
        programs = [p for p in FIELDS if (ROOT / p).exists()]
        self.assertEqual(programs, FIELDS)
        done = backout("--decl", "--jobs", "2", *programs)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr[-2000:])
        lines = done.stdout.splitlines()
        self.assertEqual(lines[-1], "carried and nowhere other than a new Gen's: ", done.stdout)
        self.assertEqual(lines[-2].split(": ", 1)[1].split(), sorted(assigned("gen_normal_carry", "self")))

    def test_normalized_mark_holds_each_carried_field(self):
        # (gen_normalized takes at the mark exactly the fields gen_normal_carry gives a round, and
        # pipeline.NormalizedProgram declares each)
        carried = assigned("gen_normal_carry", "self")
        self.assertEqual(len(carried), len(set(carried)))
        other = ["writes", "lambdas", "libs", "linkdl", "renamed", "idfull", "idtry", "own", "tvdefs"]
        self.assertEqual(assigned("gen_normalized", "n"), other + carried)
        self.assertEqual(assigned("__init__", "self", "src/pystachy_compiler/pipeline.py", "NormalizedProgram"), other + carried)
        # (each as the mark has it; nts and recursive copied, as later stages add to them)
        for st in body("gen_normal_carry"):
            want = f"n.{st.targets[0].attr}" + (".copy()" if st.targets[0].attr in ("nts", "recursive") else "")
            self.assertEqual(ast.unparse(st.value), want)


if __name__ == "__main__":
    unittest.main()
