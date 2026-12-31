"""Generated-code cost guard for already-materialized numeric list identities.

runtime.py defines the companion's getter, store and append, its clean test (pys_list_identity)
and its materialization (list_identity_slow, f.list_identity_slow in LLVM). The runtime is built
as the driver builds it: runtime.c's and runtime.py's code, linked, at -O2.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from split_runtime import whole_runtime


ROOT = Path(__file__).resolve().parents[1]
CLANG = shutil.which(str(Path(os.environ["PYSTACHY_LLVM"]) / "clang") if os.environ.get("PYSTACHY_LLVM") else "clang")
TOOLS = [shutil.which(str(Path(CLANG).parent / tool)) for tool in ("llvm-link", "opt")] if CLANG else [None]
CONSUMERS = ("pys_list_get_identity", "pys_list_append_identity", "pys_list_set_identity")
SLOW = "f.list_identity_slow"
LABEL = r"[-a-zA-Z$._0-9]+"


def blocks(ir, name):
    match = re.search(r"^define[^\n]*@" + re.escape(name) + r"\([^\n]*\{\n(.*?)^}", ir, re.M | re.S)
    if match is None:
        raise AssertionError(f"missing runtime definition: {name}")
    result = {}
    current = "entry"
    for raw in match[1].splitlines():
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        label = re.fullmatch("(" + LABEL + "):", line)
        if label:
            current = label[1]
        else:
            result.setdefault(current, []).append(line)
    if not result:
        raise AssertionError(f"empty runtime definition: {name}")
    return result


def reachable(ir, name, call_free=False):
    cfg = blocks(ir, name)
    pending = [next(iter(cfg))]
    seen = set()
    while pending:
        label = pending.pop()
        if label in seen:
            continue
        if label not in cfg:
            raise AssertionError(f"missing block {label} in {name}")
        seen.add(label)
        code = "\n".join(cfg[label])
        if call_free and re.search(r"\b(?:call|invoke|callbr)\b", code):
            continue
        yield code
        pending.extend(re.findall(r"\blabel %(" + LABEL + ")", code))


def returns_without_calls(ir, name):
    return any(re.search(r"^ret\b", code, re.M) for code in reachable(ir, name, call_free=True))


def reachable_callees(ir, name):
    return {callee for code in reachable(ir, name)
            for callee in re.findall(r"\b(?:call|invoke)\b[^\n]*@(" + LABEL + r")\(", code)}


class IdentityCostCheckerTests(unittest.TestCase):
    def test_only_reachable_call_free_returns_count(self):
        source = """define void @probe(i1 %clean) {
entry:
  br i1 %clean, label %fast, label %slow
fast:
  ret void
slow:
  call void @materialize()
  br label %fast
}
"""
        self.assertTrue(returns_without_calls(source, "probe"))
        self.assertEqual(reachable_callees(source, "probe"), {"materialize"})
        self.assertFalse(returns_without_calls(source.replace(
            "br i1 %clean, label %fast, label %slow", "br label %slow"), "probe"))
        self.assertFalse(returns_without_calls(source.replace(
            "fast:\n", "fast:\n  call void @unnecessary()\n"), "probe"))

    def test_missing_function_or_block_fails_closed(self):
        for source in ("", "define void @probe() {\nentry:\n  br label %missing\n}\n"):
            with self.subTest(source=source), self.assertRaises(AssertionError):
                returns_without_calls(source, "probe")


@unittest.skipUnless(CLANG and all(TOOLS), "clang, llvm-link and opt are required for the generated numeric-list cost guard")
class RuntimeListIdentityTests(unittest.TestCase):
    @classmethod
    def linked_runtime(cls, python_source):
        # runtime.c at the runtime's optimized C stage and runtime.py's IR (hosted compiler), linked
        # and optimized as the driver does; naming SSA values affects only readability
        with tempfile.TemporaryDirectory(prefix="pystachy-identity-") as tmp:
            py, rt, c, both, out = (Path(tmp) / n for n in ("runtime.py", "runtime-py.ll", "runtime-c.ll", "linked.bc", "runtime.ll"))
            py.write_text(python_source, encoding="utf-8")
            for command in ([CLANG, "-O2", "-S", "-emit-llvm", "-x", "c", str(ROOT / "runtime.c"), "-o", str(c),
                             "-fexceptions", "-fno-discard-value-names", "-Wno-unused-command-line-argument"],
                            [sys.executable, str(ROOT / "pystachy.py"), "rt", str(py), "-o", str(rt)],
                            [TOOLS[0], str(rt), str(c), "-o", str(both)],
                            [TOOLS[1], "-O2", "-S", str(both), "-o", str(out)]):
                result = subprocess.run(command, capture_output=True, text=True, timeout=300, cwd=ROOT)
                if result.returncode:
                    raise AssertionError(result.stderr)
            return out.read_text(encoding="latin-1")

    @classmethod
    def setUpClass(cls):
        source = whole_runtime(ROOT / "runtime.py")  # (with its parts, as one file)
        declaration = "@_rt.unchecked\ndef pys_list_identity(l: _rt.Ptr, kind: int) -> None:\n"
        if source.count(declaration) != 1:
            raise AssertionError("numeric-list identity wrapper definition not found exactly once")
        cls.optimized = cls.linked_runtime(source)
        # A real optimizer negative control: restore the mandatory nested call,
        # without weakening the runtime semantics or mocking emitted LLVM text.
        cls.noinline = cls.linked_runtime(source.replace(declaration, "@_rt.noinline\n" + declaration, 1))

    def test_clean_reads_and_stores_need_no_runtime_call(self):
        for name in CONSUMERS:
            with self.subTest(name=name):
                self.assertTrue(returns_without_calls(self.optimized, name), name)
                self.assertIn(SLOW, reachable_callees(self.optimized, name))
        # Missing/dirty companions still reach the allocating materializer.
        self.assertIn("pys_alloc", reachable_callees(self.optimized, SLOW))

    def test_out_of_line_wrapper_is_detected(self):
        for name in CONSUMERS:
            with self.subTest(name=name):
                self.assertIn("pys_list_identity", reachable_callees(self.noinline, name))
                self.assertFalse(returns_without_calls(self.noinline, name), name)


if __name__ == "__main__":
    unittest.main()
