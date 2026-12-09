"""The source frontend and the printed IR path must feed the same Wasm emitter."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.pystachy_compiler import driver
from tools import typed_ir_text
from wasm.tir_wasm import Emitter, parse

ROOT = Path(__file__).resolve().parent.parent


def source_command(*args, stdin=None, cwd=ROOT, eh="legacy", direct=True):
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYSTACHY_HOME=str(ROOT), PYTHONIOENCODING="utf-8", WASM_EH=eh)
    env.pop("WASM_GUEST_ROOTS", None)   # (the default: guest roots, which the expected modules below name)
    env.pop("WASM_DIRECT", None)
    if not direct:
        env["WASM_DIRECT"] = "0"   # (the emitter refuses every module: the LLVM route's tests)
    return subprocess.run([sys.executable, str(ROOT / "tools/wasm_from_source.py"), *args],
                          cwd=cwd, env=env, input=stdin, capture_output=True, timeout=30)


def without_lines(module):
    # the module without its last section, pystachy.lines, which only the source path writes: typed
    # IR text carries no source lines (#1719)
    name = b"\x0epystachy.lines"
    at = module.rfind(name)
    if at < 0:
        return module, False
    start = at - 1
    while module[start - 1] & 0x80:    # (the section's size, a LEB128 before the name)
        start -= 1
    start -= 1
    assert module[start] == 0, "a custom section"
    return module[:start], True


class WasmSourceTests(unittest.TestCase):
    def test_source_and_llvm_fallback_fold_the_wasi_target(self):
        # Each missing import is an independent guard: the native host's branches cannot be
        # loaded while compiling a Wasm program, including modules that the program imports.
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "platform_helper.py").write_text(
                'import sys\nif sys.platform != "wasi":\n    import wrong_platform_equal\n'
                'if sys.platform not in ("wasi", "other"):\n    import wrong_platform_member\n'
                'if not sys.platform.startswith(("wa", "ems")):\n    import wrong_platform_prefix\n'
                'IS_WASI = sys.platform == "wasi"\nif not IS_WASI:\n    import wrong_platform_flag\n'
                'def value() -> str:\n    if sys.platform == "wasi":\n        return "wasi-selected"\n'
                '    else:\n        import wrong_platform_function\n        return "unreachable"\n')
            program = work / "program.py"
            program.write_text('from platform_helper import value\nprint(value())\n')
            direct = source_command(program, "-")
            self.assertEqual(direct.returncode, 0, direct.stderr)
            self.assertIn(b"wasi-selected", direct.stdout)
            fallback = source_command(program, "-", "-", direct=False)
            self.assertEqual(fallback.returncode, 3, fallback.stderr)
            self.assertIn(b"wasi-selected", fallback.stdout)
            self.assertNotIn(b"wrong_platform", fallback.stdout)

    def test_a_wasm_compile_does_not_change_the_next_native_target(self):
        source = ('import sys\nif sys.platform == "wasi":\n    print("wasi-selected")\n'
                  'else:\n    print("native-selected")\n')
        dirs = [str(ROOT / "lib")]
        before = driver.compile_program("platform_probe.py", source, dirs, "")
        wasm = driver.compile_program("platform_probe.py", source, dirs, "", None, "wasi")
        after = driver.compile_program("platform_probe.py", source, dirs, "")
        self.assertEqual(before, after)
        self.assertIn("wasi-selected", wasm)
        self.assertNotIn("native-selected", wasm)
        if driver.PLATFORM != "wasi":
            self.assertIn("native-selected", before)
            self.assertNotIn("wasi-selected", before)

    def test_direct_and_printed_ir_are_byte_identical(self):
        with tempfile.TemporaryDirectory() as directory:
            for case in ("apps/ouro2_hello", "apps/ouro2_classes", "apps/ouro2_queens", "exceptions/exc_uncaught",
                         "exceptions/exc_class_try", "exceptions/exc_class_exit",
                         "classes/object_containers", "classes/dataclass_hash_keys",
                         "reflection/callables", "exceptions/exc_class_values", "generators/gen_protocol_noeh"):
                with self.subTest(case=case):
                    program = ROOT / f"tests/programs/{case}.py"
                    work = Path(directory) / program.stem
                    work.mkdir()
                    report, snapshot, _ = typed_ir_text.inspected(program, work)
                    self.assertEqual(report["status"], "ok")
                    printed = typed_ir_text.format_module(typed_ir_text.module_from_snapshot(snapshot))
                    expected = bytes(Emitter(parse(printed), False, True).module())
                    result = source_command(program, "-")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    module, lines = without_lines(result.stdout)
                    self.assertTrue(lines)
                    self.assertEqual(module, expected)

    def test_standard_and_legacy_handlers_from_source_and_text(self):
        program = ROOT / "tests/programs/exceptions/exc_raise.py"
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            _, snapshot, _ = typed_ir_text.inspected(program, work)
            printed = typed_ir_text.format_module(typed_ir_text.module_from_snapshot(snapshot))
            outputs = []
            for encoding in ("legacy", "standard"):
                expected = bytes(Emitter(parse(printed), encoding == "standard", True).module())
                result = source_command(program, "-", eh=encoding)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(without_lines(result.stdout)[0], expected)
                outputs.append(expected)
            self.assertNotEqual(*outputs)
            invalid = source_command(program, "-", "-", eh="invalid")
            self.assertEqual(invalid.returncode, 2)
            self.assertIn(b"WASM_EH", invalid.stderr)
            self.assertEqual(invalid.stdout, b"")

    def test_a_source_path_that_is_not_utf8_keeps_its_bytes_in_the_lines_section(self):
        # (POSIX paths are bytes: Python names an undecodable one with surrogate escapes, and the
        # lines section must give runtime.c's traceback the same bytes to open)
        with tempfile.TemporaryDirectory() as directory:
            program = os.path.join(os.fsencode(directory), b"bad_\xff.py")
            with open(program, "wb") as f:
                f.write(b"print(42)\n")
            out = os.path.join(os.fsencode(directory), b"out.wasm")
            result = source_command(program, out)
            self.assertEqual(result.returncode, 0, result.stderr)
            with open(out, "rb") as f:
                self.assertIn(b"bad_\xff.py\x00", f.read())

    def test_refusal_reuses_finalized_ir_and_frontend_errors_stay_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            program = work / "test.py"
            wasm = work / "out.wasm"
            fallback = work / "fallback.ll"
            # (WASM_DIRECT=0: the emitter refuses it, here a module that opts in to dynamic Any)
            program.write_text('# pystachy: dynamic-any\ndef numbers():\n    try:\n        yield "é雪🌲"\n'
                               '    finally:\n        print("", end="")\nfor n in numbers():\n    print(n)\n', encoding="utf-8")
            result = source_command(program, wasm, fallback, direct=False)
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertIn(b"refused: WASM_DIRECT=0", result.stderr)
            self.assertFalse(wasm.exists())
            reference = work / "reference.ll"
            subprocess.run([sys.executable, "pystachy.py", "ir", str(program), "-o", str(reference)],
                           cwd=ROOT, capture_output=True, check=True)
            self.assertEqual(fallback.read_bytes(), reference.read_bytes())
            self.assertEqual(result.stdout, b"")
            streamed = source_command(program, "-", "-", direct=False)
            self.assertEqual(streamed.returncode, 3, streamed.stderr)
            self.assertEqual(streamed.stderr, result.stderr)
            self.assertEqual(streamed.stdout, reference.read_bytes())
            fallback.unlink()
            program.write_text("def broken(:\n")
            result = source_command(program, wasm, fallback)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertFalse(wasm.exists())
            self.assertFalse(fallback.exists())
            streamed = source_command(program, "-", "-")
            self.assertEqual(streamed.returncode, 1, streamed.stderr)
            self.assertEqual(streamed.stdout, b"")

    def test_stdio_preserves_unicode_and_resolves_sibling_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "helper.py").write_text('def word() -> str:\n    return "雪"\n')
            source = 'from helper import word\nprint(word(), "é")\n'.encode()
            # A real file with the virtual diagnostic name cannot redirect imports.
            shadow = work / "other"
            shadow.mkdir()
            (work / "<codemode>.py").symlink_to(shadow / "script.py")
            virtual = source_command("-", "-", "-", stdin=source, cwd=work)
            self.assertEqual(virtual.returncode, 0, virtual.stderr)
            # Compile the same logical path on disk to check source encoding and names.
            (work / "<codemode>.py").unlink()
            (work / "<codemode>.py").write_bytes(source)
            written = source_command("<codemode>.py", "-", cwd=work)
            self.assertEqual(written.returncode, 0, written.stderr)
            self.assertEqual(virtual.stdout, written.stdout)
            self.assertIn("雪".encode(), written.stdout)


if __name__ == "__main__":
    unittest.main()
