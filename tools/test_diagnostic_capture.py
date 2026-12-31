"""Terminal diagnostic records preserve the compiler's existing rejection contract."""
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pystachy_compiler import diagnostics
from src.pystachy_compiler.emission import gen_err
from src.pystachy_compiler.exceptions import gen_exc_pending
from src.pystachy_compiler.unions import FLOATAT


ROOT = Path(__file__).resolve().parent.parent


class DiagnosticCaptureTests(unittest.TestCase):
    def setUp(self):
        self.state = patch.multiple(diagnostics, SRC="main.py", FILES=[],
                                    CAPTURE=False, CAPTURED=[], PHASE="compile")
        self.state.start()
        self.addCleanup(self.state.stop)

    def fail(self, message, line, context=None):
        output = StringIO()
        with redirect_stderr(output), self.assertRaises(SystemExit) as caught:
            diagnostics.fail(message, line, context)
        self.assertEqual(caught.exception.code, 1)
        return output.getvalue()

    def test_default_text_and_exit_do_not_capture(self):
        self.assertEqual(self.fail("name '__main__$missing' is not defined", 7),
                         "main.py:7: error: name 'missing' is not defined\n")
        self.assertEqual(diagnostics.CAPTURED, [])

    def test_capture_preserves_text_and_raw_json_characters(self):
        diagnostics.SRC = 'dir:part/quoted"-é.py'
        message = 'unexpected "value"\\path\nnext\tline\x00'
        expected = self.fail(message, 12)
        diagnostics.CAPTURE = True
        diagnostics.PHASE = "parse"
        self.assertEqual(self.fail(message, 12), expected)
        self.assertEqual(len(diagnostics.CAPTURED), 1)
        record = vars(diagnostics.CAPTURED[0])
        self.assertEqual(record, {"code": "PYS0001", "severity": "error", "phase": "parse",
                                  "message": message, "file": diagnostics.SRC,
                                  "line": 12, "context": []})
        self.assertEqual(json.loads(json.dumps(record)), record)

    def test_import_location_uses_file_index_not_colon_splitting(self):
        diagnostics.CAPTURE = True
        diagnostics.PHASE = "semantic"
        diagnostics.FILES[:] = ["main.py", "dir:with:colons/helper.py"]
        text = self.fail("name 'missing' is not defined", diagnostics.LINES + 23)
        record = diagnostics.CAPTURED[0]
        self.assertEqual(record.file, "dir:with:colons/helper.py")
        self.assertEqual(record.line, 23)
        self.assertEqual(text, f"{record.file}:23: error: {record.message}\n")
        # The next Loader.program owns another file-index space. An existing
        # diagnostic keeps its resolved source identity rather than that index.
        diagnostics.FILES[:] = ["next.py", "next-import.py"]
        diagnostics.SRC = "next.py"
        self.assertEqual(record.file, "dir:with:colons/helper.py")

    def test_internal_error_and_absent_source_line_remain_explicit(self):
        diagnostics.CAPTURE = True
        diagnostics.PHASE = "verify"
        self.fail("internal error: missing typed operation", 0)
        record = diagnostics.CAPTURED[0]
        self.assertEqual((record.code, record.phase, record.line), ("PYS9000", "verify", 0))
        self.assertEqual(record.file, "main.py")

    def test_context_is_copied_and_names_are_shown(self):
        diagnostics.CAPTURE = True
        notes = ["compiling __main__$outer(int)", "compiling helper$inner(int)"]
        self.fail("unsupported operand", 4, notes)
        notes.clear()
        self.assertEqual(diagnostics.CAPTURED[0].context,
                         ["compiling outer(int)", "compiling helper.inner(int)"])

    def generator(self, **changes):
        values = dict(retry_hierarchy=lambda msg: None, xtry="", newx={}, hints={}, newhints={}, final=False, making=[], recursive=[], line=4,
                      ncand={}, xwant={}, xnot={}, newwant={}, curfn=None, fnkey=lambda f: f, clsused={}, newlate=False, declined_here=0, wanted_here=0,
                      replaying=[], nonereads={}, stable=lambda name: name, classes={})
        values.update(changes)
        generator = SimpleNamespace(**values)
        # (Gen's accessors of these, unions.py's gen_last_pass, gen_is_wanted, gen_is_declined,
        # gen_hint_has and gen_hint, without the log of first reads)
        generator.last_pass = lambda: generator.final
        generator.is_wanted = lambda attempt: attempt in generator.xwant
        generator.is_declined = lambda attempt: attempt in generator.xnot
        generator.hint_has = lambda key: key in generator.hints
        generator.hint = lambda key, default="": generator.hints.get(key, default)
        # (and exceptions.py's gen_exc_pending: no exception class's __init__ waits for a join)
        generator.exc_pending = lambda: gen_exc_pending(generator)
        return generator

    def test_error_after_a_late_specialization_restarts_the_pass(self):
        # code made a specialization of a subclass whose own __init__ is a class template, which the
        # next pass makes before code is compiled (program.py's late_sub): an error may come of the
        # hierarchy it joined late, so the pass ends in NeedHierarchy and captures nothing
        diagnostics.CAPTURE = True
        generator = self.generator(newlate=True, final=True)
        with redirect_stderr(StringIO()) as output:
            with self.assertRaises(diagnostics.NeedHierarchy):
                gen_err(generator, "'Animal' object has no method 'bark'")
            self.assertEqual(output.getvalue(), "")
        self.assertEqual(diagnostics.CAPTURED, [])

    def test_speculative_retry_paths_capture_no_terminal_error(self):
        diagnostics.CAPTURE = True
        for generator in (self.generator(xtry="comparison"),
                          self.generator(newhints={"local": "int | str"})):
            with self.subTest(generator=generator), redirect_stderr(StringIO()) as output:
                with self.assertRaises(diagnostics.Rejoin):
                    gen_err(generator, "tentative mismatch")
                self.assertEqual(output.getvalue(), "")
                self.assertEqual(diagnostics.CAPTURED, [])
        self.assertEqual(generator.newhints, {"local": "int | str"})

    def test_error_after_a_provisional_field_read_restarts_the_pass(self):
        # a read of a field only None has held, whose type a store compiled later gives
        # (declarations.none_field, #2283), may be what the error comes of: the pass ends in
        # Rejoin and asks for one in which that read is an error itself, capturing nothing
        diagnostics.CAPTURE = True
        generator = self.generator(nonereads={"pending TS-1._ready_nodes": "main.py:13", "C.x": "main.py:2"})
        with redirect_stderr(StringIO()) as output:
            with self.assertRaises(diagnostics.Rejoin):
                gen_err(generator, "'None' object is not subscriptable")
            self.assertEqual(output.getvalue(), "")
        self.assertEqual(diagnostics.CAPTURED, [])
        self.assertEqual(generator.newhints, {"none-field-strict:TS-1._ready_nodes": "1"})
        # (on the last pass, the error is reported as it is)
        generator = self.generator(nonereads={"pending TS-1._ready_nodes": "main.py:13"}, final=True)
        with redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit):
                gen_err(generator, "'None' object is not subscriptable")
        self.assertEqual(generator.newhints, {})

    def test_error_asks_for_the_function_s_narrowings(self):
        # an error in a function whose isinstance() tests of class tuples narrowed nothing asks
        # for those narrowings (Gen.xwant), not another function's or one already declined
        diagnostics.CAPTURE = True
        mine = "narrow:f:3:x:union[A,B]"
        generator = self.generator(curfn="f", ncand={mine: True, "narrow:g:5:y:union[A,B]": True, "narrow:f:7:z:union[A,B]": True},
                                   xnot={"narrow:f:7:z:union[A,B]": True})
        with redirect_stderr(StringIO()) as output:
            with self.assertRaises(diagnostics.Rejoin):
                gen_err(generator, "'Base' object has no method 'label'")
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(diagnostics.CAPTURED, [])
        self.assertEqual(generator.newwant, {mine: True})
        # (an error that a join may explain restarts for the join first, asking for nothing)
        generator = self.generator(curfn="f", ncand={mine: True}, newhints={"local": "int | str"})
        with redirect_stderr(StringIO()):
            with self.assertRaises(diagnostics.Rejoin):
                gen_err(generator, "'Base' object has no method 'label'")
        self.assertEqual(generator.newwant, {})

    def test_typed_class_objects_retry_as_class_boxes(self):
        # (class_values.py) an error in a program a dynamic-Any module of which, without a
        # type[C] annotation, read a class as a typed class object is no terminal error yet;
        # Gen.clsused holds no module that names type[C]
        diagnostics.CAPTURE = True
        generator = self.generator(clsused={3: True}, final=True)
        with redirect_stderr(StringIO()) as output, self.assertRaises(diagnostics.ClassBoxes):
            gen_err(generator, "expected type[A], got Any")
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(diagnostics.CAPTURED, [])
        annotated = self.generator(clsused={}, final=True)
        with redirect_stderr(StringIO()) as output, self.assertRaises(SystemExit):
            gen_err(annotated, "expected type[A], got Any")
        self.assertEqual(output.getvalue(), "main.py:4: error: expected type[A], got Any\n")

    def test_terminal_specialization_context_matches_legacy_message(self):
        diagnostics.CAPTURE = True
        diagnostics.PHASE = "semantic"
        notes = ["compiling outer(int) for the call at main.py:9",
                 "compiling inner(int) for the call at main.py:6"]
        generator = self.generator(making=notes, newhints={"local": "str"}, final=True)
        with redirect_stderr(StringIO()) as output, self.assertRaises(SystemExit) as caught:
            gen_err(generator, "expected int, got str")
        self.assertEqual(caught.exception.code, 1)
        expected = "expected int, got str (" + "; ".join(reversed(notes)) + ")"
        self.assertEqual(output.getvalue(), f"main.py:4: error: {expected}\n")
        self.assertEqual(diagnostics.CAPTURED[0].message, expected)
        self.assertEqual(diagnostics.CAPTURED[0].context, notes)

    def test_float_join_note_names_the_first_int(self):
        # an error of a pass after a location annotated float joined an int it was given (#1534)
        # names where the program first gave it one; one without such a join has no note
        diagnostics.CAPTURE = True
        generator = self.generator(hints={FLOATAT: "main.py:2"}, final=True)
        with redirect_stderr(StringIO()) as output, self.assertRaises(SystemExit):
            gen_err(generator, "expected float, got float | int")
        note = " (note: what is annotated float and was given an int at main.py:2 holds an int | float"
        self.assertTrue(output.getvalue().startswith("main.py:4: error: expected float, got float | int" + note))
        self.assertTrue(diagnostics.CAPTURED[0].message.startswith("expected float, got float | int" + note))
        generator = self.generator(hints={"global:x": "float | int"}, final=True)
        with redirect_stderr(StringIO()) as output, self.assertRaises(SystemExit):
            gen_err(generator, "expected float, got float | int")
        self.assertEqual(output.getvalue(), "main.py:4: error: expected float, got float | int\n")

    def test_real_compilation_keeps_output_and_context(self):
        # Each compilation has its own worker: these tests do not imply that the
        # compiler's other process-global tables support concurrent/reused sessions.
        script = '''
from contextlib import redirect_stderr
from io import StringIO
import json
import sys
from src.pystachy_compiler import diagnostics, driver
diagnostics.SRC = "specialize.py"
diagnostics.CAPTURE = sys.argv[1] == "capture"
diagnostics.PHASE = "semantic"
source = "def inner(value):\\n    return value + 'x'\\ndef outer(value):\\n    return inner(value)\\nouter(1)\\n"
with redirect_stderr(StringIO()) as output:
    try:
        driver.compile_program("specialize.py", source, [], "")
    except SystemExit as failure:
        code = failure.code
    else:
        raise AssertionError("invalid source unexpectedly compiled")
print(json.dumps({"code": code, "stderr": output.getvalue(),
                  "diagnostics": [vars(d) for d in diagnostics.CAPTURED]}))
'''
        results = []
        for mode in ("plain", "capture"):
            process = subprocess.run([sys.executable, "-c", script, mode], cwd=ROOT,
                                     text=True, capture_output=True, timeout=30)
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            results.append(json.loads(process.stdout))
        plain, captured = results
        self.assertEqual(plain["diagnostics"], [])
        self.assertEqual((plain["code"], plain["stderr"]),
                         (captured["code"], captured["stderr"]))
        self.assertEqual(len(captured["diagnostics"]), 1)
        record = captured["diagnostics"][0]
        self.assertEqual((record["file"], record["line"]), ("specialize.py", 2))
        self.assertEqual(len(record["context"]), 2)
        self.assertIn("compiling outer(int)", record["context"][0])
        self.assertIn("compiling inner(int)", record["context"][1])


if __name__ == "__main__":
    unittest.main()
