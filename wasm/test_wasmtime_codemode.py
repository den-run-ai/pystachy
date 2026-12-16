"""End-to-end Wasmtime host tests using the built native emitter and WASI runtime."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from wasm.run_wasmtime import Runner


# tests/run.sh's untraced(): recordings keep an uncaught error's last line alone
TRACEBACK = re.compile(rb"^Traceback \(most recent call last\):\n(?:  .*\n)*", re.MULTILINE)

# wasm/test_codemode.mjs's traced program, whose uncaught errors run.mjs reports with CPython's
# tracebacks
TRACED = """import sys


def divide(a: int, b: int, c: int) -> int:
    x = a // b
    y = a // c
    return x + y


def lookup(d: dict[str, int], k: str) -> int:
    return d[k]


def down(n: int) -> int:
    return down(n + 1) + 1


def chain(k: str) -> int:
    try:
        return lookup({"a": 1}, k)
    finally:
        print("finally")


if sys.argv[1] == "divide":
    print(divide(6, 2, 3))
    print(divide(6, 2, 0))
elif sys.argv[1] == "lookup":
    print(lookup({"a": 1}, "b"))
elif sys.argv[1] == "down":
    print(down(0))
else:
    print(chain("b"))
"""

# Calls that alternate between two functions, so that no frame repeats the one before it (a report
# folds a fourth repeat into "[Previous line repeated ...]")
NESTED = """import sys


def ping(n: int) -> int:
    if n == 0:
        return {"a": 1}["b"]
    return pong(n - 1) + 1


def pong(n: int) -> int:
    return ping(n - 1) + 1


print(ping(int(sys.argv[1])))
"""

# A host that enables faulthandler after the engine exists takes over the signals Wasmtime's traps
# raise, so keeping a raise's stack must not trap by a signal
FAULTHANDLER = """import faulthandler
import sys
from pathlib import Path

from wasm.run_wasmtime import Runner

runner = Runner(Path(sys.argv[1]))
faulthandler.enable()
program = runner.compile(Path(sys.argv[2]).read_bytes())
sys.exit(runner.run(program, args=("program", "chain")))
"""


class CodeModeTests(unittest.TestCase):
    def test_tool_reply_on_both_routes(self):
        header = 'from codemode import call\n'
        sources = {
            "direct": header + '''try:
    print(int(call("lookup", "λ")))
except ValueError:
    print("caught ValueError")
''',
            "program": header + 'print(call("lookup", "λ"))\n',
        }
        runner = Runner(Path(os.environ.get("WASM_RUNTIME", "build/wasm")) / "runtime.wasm")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, binary, out, err = [root / name for name in ("tool.py", "tool.wasm", "out", "err")]
            for route, text in sources.items():
                with self.subTest(route=route):
                    source.write_text(text, encoding="utf-8")
                    subprocess.run(["wasm/build.sh", route, source, binary], check=True,
                                   env={**os.environ, "WASM_EH": "standard"})
                    program = runner.compile(binary.read_bytes())
                    self.assertEqual(program.data_size is not None, route == "direct")
                    self.assertEqual(program.has_handlers, route == "direct")
                    calls = []

                    def lookup(payload, calls=calls):
                        calls.append(payload)
                        return "résultat"

                    self.assertEqual(runner.run(program, stdout=out, stderr=err, tools={"lookup": lookup}), 0)
                    self.assertEqual(calls, ["λ"])
                    self.assertEqual(out.read_text(), "caught ValueError\n" if route == "direct" else "résultat\n")
                    self.assertEqual(err.read_bytes(), b"")

    def test_direct_recordings(self):
        runner = Runner(Path(os.environ.get("WASM_RUNTIME", "build/wasm")) / "runtime.wasm")
        with tempfile.TemporaryDirectory() as directory:
            binary, out, err = [Path(directory) / name for name in ("program.wasm", "out", "err")]
            for fixture in ("containers/tuple_runtime_object_compare", "containers/dict_user_hash",
                            "classes/object_containers", "generics/template_empty_forward",
                            "classes/builtin_dict_basic", "classes/builtin_list_token_list",
                            "reflection/callables", "exceptions/exc_class_values", "generators/gen_resume_typed_iterators",
                            "generators/gen_suspend_temporaries", "generators/gen_protocol_noeh", "generators/gen_resume_depth", "generators/gen_tree",
                            "library/lib_atexit", "library/lib_atexit_exit", "library/lib_atexit_uncaught"):
                with self.subTest(fixture=fixture):
                    source = Path("tests/programs") / (fixture + ".py")
                    subprocess.run(["wasm/build.sh", "direct", source, binary], check=True,
                                   env={**os.environ, "WASM_EH": "standard"})
                    program = runner.compile(binary.read_bytes())
                    self.assertIsNotNone(program.data_size)
                    status = runner.run(program, stdout=out, stderr=err)
                    self.assertEqual(out.read_bytes() + f"[exit {status}]\n".encode(),
                                     source.with_suffix(".out").read_bytes())
                    expected_error = source.with_suffix(".err")
                    expected = expected_error.read_bytes() if expected_error.exists() else b""
                    if source.stem == "lib_atexit":
                        expected = (b"Exception ignored in atexit callback:\nSystemExit: 3\n"
                                    b"Exception ignored in atexit callback:\n" + expected)
                    self.assertEqual(TRACEBACK.sub(b"", err.read_bytes()), expected)

    def test_tracebacks(self):
        # Each frame from a trap's backtrace and the module's pystachy.lines, without source lines
        # (no directory mounts). Wasmtime keeps 20 frames: the recursion's report is its last line.
        cases = {
            "divide": ("5\n", [(27, "<module>"), (6, "divide")], "ZeroDivisionError: integer division or modulo by zero"),
            "lookup": ("", [(29, "<module>"), (11, "lookup")], "KeyError: 'b'"),
            "down": ("", [], "RecursionError: maximum recursion depth exceeded"),
            "chain": ("finally\n", [(33, "<module>"), (20, "chain"), (11, "lookup")], "KeyError: 'b'"),
        }
        plain = TRACED.replace("    try:\n", '    if k == "":\n').replace("    finally:\n", "    else:\n")
        runtime = Path(os.environ.get("WASM_RUNTIME", "build/wasm")) / "runtime.wasm"
        traced, untraced = Runner(runtime), Runner(runtime, tracebacks=False)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            out, err = root / "out", root / "err"
            for name, text in (("try", TRACED), ("plain", plain)):
                source, binary = root / f"{name}.py", root / f"{name}.wasm"
                source.write_text(text, encoding="utf-8")
                subprocess.run(["wasm/build.sh", "direct", source, binary], check=True,
                               env={**os.environ, "WASM_EH": "standard"})
                for runner in (traced, untraced):
                    program = runner.compile(binary.read_bytes())
                    for arg, (printed, frames, last) in cases.items():
                        if name == "plain" and arg == "chain":
                            continue
                        with self.subTest(program=name, case=arg, tracebacks=runner.tracebacks):
                            self.assertEqual(runner.run(program, args=("program", arg), stdout=out, stderr=err), 1)
                            self.assertEqual(out.read_text(), printed)
                            expected = ["Traceback (most recent call last):"] if frames and runner.tracebacks else []
                            for line, function in frames if runner.tracebacks else []:
                                expected.append(f'  File "{source}", line {line}, in {function}')
                            self.assertEqual(err.read_text(), "\n".join([*expected, last, ""]))

    def test_traceback_depth(self):
        # A backtrace keeps 20 frames, the trap's, the runtime's and the program's together: 8
        # program frames are reported in full, and a deeper stack's report is its last line
        runtime = Path(os.environ.get("WASM_RUNTIME", "build/wasm")) / "runtime.wasm"
        runner = Runner(runtime)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, binary, err = root / "nested.py", root / "nested.wasm", root / "err"
            source.write_text(NESTED, encoding="utf-8")
            subprocess.run(["wasm/build.sh", "direct", source, binary], check=True)
            program = runner.compile(binary.read_bytes())
            frames = [(14, "<module>"), *[(7, "ping"), (11, "pong")] * 3, (6, "ping")]
            for depth, shown in ((6, frames), (40, [])):
                with self.subTest(depth=depth):
                    self.assertEqual(runner.run(program, args=("program", str(depth)), stderr=err), 1)
                    expected = ["Traceback (most recent call last):"] if shown else []
                    expected += [f'  File "{source}", line {line}, in {function}' for line, function in shown]
                    self.assertEqual(err.read_text(), "\n".join([*expected, "KeyError: 'b'", ""]))
            self.assertEqual(runner.backtrace_cap, 20)

    def test_traceback_under_faulthandler(self):
        runtime = Path(os.environ.get("WASM_RUNTIME", "build/wasm")) / "runtime.wasm"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, binary = root / "traced.py", root / "traced.wasm"
            source.write_text(TRACED, encoding="utf-8")
            subprocess.run(["wasm/build.sh", "direct", source, binary], check=True,
                           env={**os.environ, "WASM_EH": "standard"})
            done = subprocess.run([sys.executable, "-c", FAULTHANDLER, runtime, binary],
                                  capture_output=True, text=True, timeout=60,
                                  env={**os.environ, "PYTHONPATH": str(Path.cwd())})
            self.assertEqual(done.returncode, 1, done.stderr)
            self.assertEqual(done.stdout, "finally\n")
            self.assertIn(f'  File "{source}", line 11, in lookup\nKeyError: \'b\'\n', done.stderr)
