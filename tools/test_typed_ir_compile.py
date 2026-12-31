"""A module printed at the lowering boundary compiles to the LLVM module the compiler emits.

tools/typed_ir_text.py's module text holds what LLVM lowering reads (docs/typed-ir.md, "Text
form"). Each program of SAMPLE is inspected, its typed-after module printed, parsed back and
compiled with the compiler's own lowering (compile_module), and the LLVM must equal what the
compiler emitted in that inspection, byte for byte. The sample covers classes, closures,
generators, exceptions, unions, dynamic Any, promoting ints, tuples returned by value, closed
recursion, the key kinds of empty dicts and sets, object dispatchers and C externs; a module with
LLVM line tables and an extension module (pystachy ext) round-trip as well.

Run with python3 -m unittest discover -s tools -p test_typed_ir_compile.py.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import typed_ir_text as text

ROOT = Path(__file__).resolve().parent.parent
TOOL = [sys.executable, str(ROOT / "tools/typed_ir_text.py")]
# each program and what its module shows of lowering's state (features)
SAMPLE = {
    "tests/programs/classes/inheritance_secondary.py": {"classes", "dynamic", "objects"},
    "tests/programs/classes/inheritance_union_family.py": {"unions", "closed", "tupleret", "exceptions"},
    "tests/programs/classes/init_closure_field.py": {"closures", "methods"},
    "tests/programs/generators/gen_close.py": {"generators", "exceptions"},
    "tests/programs/generators/gen_protocol_gc.py": {"generators", "protocol"},
    "tests/programs/library/lib_weakref_generator_holder.py": {"generators", "drops", "exceptions", "protocol"},
    "tests/programs/exceptions/exc_as_rebind.py": {"exceptions"},
    "tests/programs/inference/dynany_generator_channel_protocol.py": {"dynamic", "drops"},
    "tests/programs/classes/cmp_notimplemented_enum_big.py": {"promoting", "templates"},
    "tests/programs/containers/tuples_and_classes.py": {"tupleret", "constants"},
    "tests/programs/containers/empty_containers.py": {"keykinds"},
    "tests/programs/generics/template_empty_forward.py": {"built", "descriptors"},
    "tests/programs/classes/dataclass_hash_keys.py": {"hashed", "objects"},
    "tests/ffi/c_ctypes_bytes.py": {"externs"},
    "tests/programs/classes/builtin_list_as_param.py": {"builtins"},
    "tests/programs/classes/protocol_append.py": {"interfaces"},
    "tests/programs/library/lib_weakref_generator_done.py": {"generators", "lifetimes"},
    "tests/programs/library/lib_weakref_bound_rebind.py": {"lifetimes"},
    "tests/programs/library/lib_weakref_iterator_done.py": {"generators", "lifetimes"},
}


def features(module):
    """What a module record shows of the state that lowering reads."""
    a = module["attributes"]
    ops = {i["op"] for r in module["functions"] for b in r["blocks"] for i in b["operations"]}
    attributes = [r["attributes"] for r in module["functions"]]
    kinds = [k["kind"] + k["built"] for k in module["key_kinds"]]
    found = {
        "classes": any(c["fields"] and not c["template"] for c in module["classes"].values()),
        "templates": any(c["template"] for c in module["classes"].values()),
        "interfaces": any(c["interface"] for c in module["classes"].values()),
        "methods": any(f["class"] != "" for f in attributes),
        "closures": "icall" in ops,
        "generators": any(r["coroutine"] for r in module["functions"]),
        "drops": "gen.drop" in ops,
        "exceptions": "landing" in ops,
        "unions": any(op.startswith("union.") for op in ops),
        "dynamic": a["dynamic"], "promoting": a["promoting"], "protocol": a["protocol"],
        "tupleret": any(f["tupleret"] > 0 for f in attributes) and any(f["tuplecalls"] for f in attributes),
        "closed": any(f["closed"] and f["rdepth"] != "" for f in attributes),
        "constants": any(c["kind"] == "tuple" for c in module["constants"]),
        "keykinds": any(k["kind"] != "" for k in module["key_kinds"]),
        "built": any(k["built"] != "" for k in module["key_kinds"]),
        "descriptors": any("ptrtoint" in k for k in kinds),
        "objects": len(a["objects"]) > 0, "hashed": len(a["hashed"]) > 0,
        "externs": any(x["c"] for x in module["externs"]),
        "builtins": any(c["builtin"] != "" for c in module["classes"].values()),
        "lifetimes": len(a["weakrefs"]) > 0 or len(a["ids"]) > 0,
    }
    return {name for name, present in found.items() if present}


class RoundTripTests(unittest.TestCase):
    """Print, parse, compile, compare: the module text is complete for lowering."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory(prefix=".typed-ir-compile-")
        cls.inspections = {}
        for program in SAMPLE:
            directory = Path(cls.directory.name) / program.replace("/", "_")
            directory.mkdir()
            cls.inspections[program] = text.inspected(ROOT / program, directory)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def module(self, program):
        report, snapshot, llvm = self.inspections[program]
        self.assertEqual(report["status"], "ok", report["diagnostics"])
        return text.module_from_snapshot(snapshot), llvm

    def test_each_programs_module_compiles_to_the_compilers_llvm(self):
        covered = set()
        for program, expected in SAMPLE.items():
            with self.subTest(program=program):
                module, llvm = self.module(program)
                self.assertEqual(text.refusals(module), [])
                written = text.format_module(module)
                parsed = text.parse_module(written)
                self.assertEqual(text.format_module(parsed), written)
                lowered = text.compile_module(parsed)
                self.assertTrue(lowered == llvm, text.first_difference(llvm, lowered) if lowered != llvm else "")
                found = features(parsed)
                self.assertLessEqual(expected, found)
                covered |= found
        self.assertEqual(covered, {"classes", "templates", "interfaces", "methods", "closures", "generators", "drops", "exceptions", "unions",
                                   "dynamic", "promoting", "protocol", "tupleret", "closed", "constants", "keykinds", "built",
                                   "descriptors", "objects", "hashed", "externs", "builtins", "lifetimes"})

    def test_a_local_bound_again_to_another_type_clears_its_old_slot(self):
        # (keep_bindings: the store into the name's new slot first clears its old one, so that the
        # keep of the old slot at each return holds its object only where the return comes first;
        # the store into its tag where unionslots splits the new slot, and in kernel's version for
        # its known callback too, whose entry in kernel returns its result)
        module, _ = self.module("tests/programs/library/lib_weakref_bound_rebind.py")
        expected = {"@f.rebound": ("a", "int", 2), "@f.to_class": ("a", "Other", 1), "@f.to_union": ("a.tag", "int", 1),
                    "@f.kernel": ("a", "int", 2), "@f.kernel.callback1": ("a", "int", 1)}
        for symbol in expected:
            fresh_text, fresh_type, exits = expected[symbol]
            with self.subTest(function=symbol):
                record = next(r for r in module["functions"] if r["symbol"] == symbol)
                old = next(f"%a.{x['results'][0]}" for x in record["slots"] if x["text"] == "a" and x["type"] == "Node")
                fresh = next(f"%{fresh_text}.{x['results'][0]}" for x in record["slots"] if x["text"] == fresh_text and x["type"] == fresh_type)
                rebinds, returns = 0, 0
                for block in record["blocks"]:
                    ops = block["operations"]
                    for k, i in enumerate(ops):
                        if i["op"] == "mem.store" and i["operands"][0]["value"] == fresh:
                            rebinds += 1
                            self.assertEqual([(x["value"], x["type"]) for x in ops[k - 1]["operands"]] if ops[k - 1]["op"] == "mem.store" else [],
                                             [(old, "&Node"), ("null", "Node")])
                        if i["op"] in ("ret", "ret.none"):
                            returns += 1
                            loads = {f"%t{x['results'][0]}" for x in ops[:k] if x["op"] == "mem.load" and x["operands"][0]["value"] == old}
                            self.assertEqual(len([x for x in ops[:k] if x["op"] == "keep" and x["operands"][0]["value"] in loads]), 1)
                self.assertEqual((rebinds, returns), (1, exits))
                if symbol.startswith("@f.kernel"):  # (nor a slot of b, which del unbinds: IFn.unkept)
                    self.assertEqual(self.kept(record, "b"), (1, []))
        # (where charslots takes away the store into the new slot, nothing marks where the old
        # binding ends: its slot is not kept, nor cleared, as before keep_bindings)
        record = next(r for r in module["functions"] if r["symbol"] == "@f.to_char")
        self.assertEqual(self.kept(record, "a"), (1, []))
        self.assertEqual([x for b in record["blocks"] for x in b["operations"] if x["op"] == "mem.store" and x["operands"][1]["value"] == "null"], [])

    def kept(self, record, name):
        # (how many slots of name record has of an object type, and the keeps of what they hold)
        held = {f"%{name}.{x['results'][0]}" for x in record["slots"] if x["text"] == name and x["type"] != "int"}
        loads = {f"%t{x['results'][0]}" for b in record["blocks"] for x in b["operations"] if x["op"] == "mem.load" and x["operands"][0]["value"] in held}
        return len(held), [x for b in record["blocks"] for x in b["operations"] if x["op"] == "keep" and x["operands"][0]["value"] in loads]

    def test_a_finished_generator_clears_the_value_it_yielded_last(self):
        # (gen.ret: the frame, which a caller keeps while it holds the generator, keeps neither its
        # slots nor the value it yielded last, release_frame)
        _, llvm = self.module("tests/programs/library/lib_weakref_generator_done.py")
        lines = llvm.split("\n")
        ends = [k for k in range(len(lines)) if lines[k] == "  br label %coro.final"]
        self.assertGreaterEqual(len(ends), 2)
        for k in ends:
            start = max(j for j in range(k) if lines[j].endswith(":") and not lines[j].startswith(" "))
            self.assertIn("  store i64 0, ptr %coro.promise", lines[start:k])

    def test_a_generator_or_an_iterator_binding_is_kept(self):
        # (as any other binding: a finished, closed or thrown-into generator's frame and an
        # exhausted iterator hold nothing, as CPython's, which the programs check; and the Node)
        cases = {"tests/programs/library/lib_weakref_generator_done.py": {"@f.run": "g", "@f.last": "g", "@f.failed": "g c t s"},
                 "tests/programs/library/lib_weakref_iterator_done.py": {"@f.lists": "it", "@f.values": "vi", "@f.mixed": "m"}}
        for program in cases:
            module, _ = self.module(program)
            for symbol in cases[program]:
                record = next(r for r in module["functions"] if r["symbol"] == symbol)
                for name in cases[program][symbol].split():
                    with self.subTest(function=symbol, name=name):
                        held, keeps = self.kept(record, name)
                        self.assertEqual(held, 1)
                        self.assertGreaterEqual(len(keeps), 1)
                if symbol == "@f.failed" or program.endswith("iterator_done.py"):
                    held, keeps = self.kept(record, "here")
                    self.assertEqual(held, 1)
                    self.assertGreaterEqual(len(keeps), 1)

    def test_a_generator_releases_its_frame_where_it_finishes(self):
        # (release_frame: at gen.ret, before a raise or throw that leaves its landing, finished, and
        # where destroying one goes from a suspend to coro.cleanup, coro.release: the value it
        # yielded last and its frame past the promise, which the holder case observes)
        module, llvm = self.module("tests/programs/library/lib_weakref_generator_holder.py")
        finished = [i["op"] for r in module["functions"] for b in r["blocks"] for i in b["operations"]
                    if i["op"] in ("raise", "throw") and i["immediate"] == 1]
        self.assertGreaterEqual(len(finished), 4)  # (each generator's pep479 raise and throw)
        lines = llvm.split("\n")
        released = "  call void @llvm.memset.p0.i64("
        counts = {"final": 0, "raise": 0, "release": 0}
        for k in range(len(lines)):
            line = lines[k]
            kind = "final" if line == "  br label %coro.final" else "release" if line == "  br label %coro.cleanup" else \
                "raise" if line.startswith("  call void @pys_raise(") or line.startswith("  call void @pys_throw(") else ""
            if kind == "":
                continue
            start = max(j for j in range(k) if lines[j].endswith(":") and not lines[j].startswith(" "))
            block = lines[start:k]
            if kind == "raise" and not any(released in x for x in block):
                continue  # (an ordinary raise, which no finished generator makes)
            with self.subTest(line=k, kind=kind):
                self.assertTrue(any(x.startswith(released) for x in block))
                self.assertIn("  store i64 0, ptr %coro.promise", block)
                self.assertTrue(any("call i64 @llvm.coro.size.i64()" in x for x in block))
                if kind == "release":
                    self.assertEqual(lines[start], "coro.release:")
            counts[kind] += 1
        self.assertGreaterEqual(counts["final"], 4)
        self.assertEqual(counts["raise"], len(finished))
        self.assertGreaterEqual(counts["release"], 4)
        suspends = [x for x in lines if x.startswith("  switch i8 ") and "i8 1, label %coro." in x]
        self.assertTrue(all(x.endswith("i8 1, label %coro.release]") == ("%coro.last" not in x) for x in suspends))

    def test_compile_mode_writes_the_compilers_llvm(self):
        program = "tests/programs/classes/inheritance_union_family.py"
        module, llvm = self.module(program)
        with tempfile.TemporaryDirectory() as directory:
            listing, output = Path(directory) / "module.tir", Path(directory) / "module.ll"
            listing.write_text(text.format_module(module, True), encoding="utf-8")
            checked = subprocess.run(TOOL + ["check", str(listing)], capture_output=True, text=True, timeout=120)
            self.assertEqual(checked.returncode, 0, checked.stderr)
            compiled = subprocess.run(TOOL + ["compile", str(listing), "-o", str(output)], capture_output=True, text=True, timeout=120)
            self.assertEqual((compiled.returncode, compiled.stderr), (0, ""))
            self.assertEqual(output.read_bytes(), llvm.encode("latin-1"))
            # (standard output, where no -o names a file)
            printed = subprocess.run(TOOL + ["compile", str(listing)], capture_output=True, timeout=120)
            self.assertEqual(printed.stdout, llvm.encode("latin-1"))

    def test_a_module_with_line_tables_compiles_to_the_compilers_llvm(self):
        # (PYSTACHY_DEBUG_LINES=1: its files, their directory and each definition's line, with each
        # instruction's location, which the text then prints; a program that imports a package,
        # whose files the line tables name too)
        program = ROOT / "tests/programs/classes/class_nested_import.py"
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"PYSTACHY_DEBUG_LINES": "1"}):
            report, snapshot, llvm = text.inspected(program, Path(directory))
        self.assertEqual(report["status"], "ok", report["diagnostics"])
        module = text.module_from_snapshot(snapshot)
        self.assertEqual(text.refusals(module), [])
        self.assertEqual((module["attributes"]["debuglines"], module["attributes"]["directory"]), (True, str(ROOT)))  # (inspected runs it there)
        self.assertGreater(len(module["source_files"]), 1)
        self.assertEqual(module["source_files"][0]["path"], str(program))
        written = text.format_module(module)
        self.assertIn(" loc(", written)
        self.assertIn("!DISubprogram", llvm)
        parsed = text.parse_module(written)
        self.assertEqual(text.format_module(parsed), written)
        lowered = text.compile_module(parsed)
        self.assertTrue(lowered == llvm, text.first_difference(llvm, lowered) if lowered != llvm else "")
        # (each of them is read: a definition's line, a file's path, the directory)
        for change in (lambda m: m["functions"][0]["attributes"].update(line=m["functions"][0]["attributes"]["line"] + 1),
                       lambda m: m["source_files"][0].update(path="other.py"),
                       lambda m: m["attributes"].update(directory="/elsewhere")):
            changed = json.loads(json.dumps(parsed))
            change(changed)
            self.assertNotEqual(text.compile_module(changed), llvm)
        dropped = json.loads(json.dumps(parsed))
        dropped["attributes"]["directory"] = ""
        self.assertIn("but no files or directory for them to name", text.refusals(dropped)[0])

    def test_an_extension_module_compiles_to_the_compilers_llvm(self):
        # (pystachy ext: the module's name and the functions CPython sees, in the order of its
        # table; an exception class of the program leaves as its builtin base, @pyx_excbase)
        program = ROOT / "tests/ffi/ext/fastmath.py"
        with tempfile.TemporaryDirectory() as directory:
            report, snapshot, llvm = text.inspected(program, Path(directory), extension=True)
        self.assertEqual(report["status"], "ok", report["diagnostics"])
        self.assertEqual(report["settings"]["extension"], "fastmath")
        self.assertIn("define ptr @PyInit_fastmath()", llvm)
        module = text.module_from_snapshot(snapshot)
        self.assertEqual(text.refusals(module), [])
        self.assertEqual(module["attributes"]["extension"], "fastmath")
        names = {r["symbol"]: r["attributes"]["name"] for r in module["functions"]}
        self.assertEqual([names[x["function"]] for x in module["entries"]][:4], ["fib", "check", "shout", "words"])
        self.assertEqual(module["classes"]["_TooBig"]["exception"], "ValueError")
        written = text.format_module(module)
        self.assertIn("\n  entry @f.fib\n", written)
        parsed = text.parse_module(written)
        self.assertEqual(text.format_module(parsed), written)
        lowered = text.compile_module(parsed)
        self.assertTrue(lowered == llvm, text.first_difference(llvm, lowered) if lowered != llvm else "")
        # (the entries' order is that of CPython's table, whose index names each)
        swapped = json.loads(json.dumps(parsed))
        swapped["entries"][:2] = swapped["entries"][1::-1]
        self.assertNotEqual(text.compile_module(swapped), llvm)
        # (an entry is a public function of the main module that the module compiles, named once)
        private = next(symbol for symbol, name in names.items() if name == "_helper")
        for change, expected in ((lambda m: m["entries"].append({"function": private}), "_helper is not a public function of the main module"),
                                 (lambda m: m["entries"].append({"function": "@f.none"}), "entry @f.none: no function of the module"),
                                 (lambda m: m["entries"].append(dict(m["entries"][0])), "a second entry named fib"),
                                 (lambda m: m["attributes"].update(extension=""), "entries are an extension module's")):
            with self.subTest(expected=expected):
                changed = json.loads(json.dumps(parsed))
                change(changed)
                with self.assertRaisesRegex(text.TextError, expected):
                    text.compile_module(changed)

    def test_a_runtime_module_compiles_to_the_compilers_llvm(self):
        # (pystachy rt: runtime.py's functions under their C names, with runtime.c's types, which
        # the module defines and so does not declare; a small file of them, as rt compiles it)
        source = ("import math\n\nimport _rt\n\n\ndef pys_m_degrees(x: float) -> float:\n"
                  "    return x * (180.0 / 3.141592653589793)\n\n\n"
                  "def pys_m_isclose(a: float, b: float, rel_tol: float, abs_tol: float) -> int:\n"
                  "    if rel_tol < 0.0 or abs_tol < 0.0:\n        raise ValueError(\"tolerances must be non-negative\")\n"
                  "    return 1 if a == b else 0\n\n\n"
                  "def pys_m_radians(x: float) -> float:\n"
                  "    return x / (math.degrees(x) / x) if x != 0.0 else 0.0\n")
        with tempfile.TemporaryDirectory() as directory:
            program = Path(directory) / "rt_small.py"
            program.write_text(source)
            report, snapshot, llvm = text.inspected(program, Path(directory), runtime=True)
        self.assertEqual(report["status"], "ok", report["diagnostics"])
        self.assertEqual(report["settings"]["command"], "rt")
        self.assertIn("define double @pys_m_degrees(double", llvm)
        module = text.module_from_snapshot(snapshot)
        self.assertEqual(text.refusals(module), [])
        self.assertTrue(module["attributes"]["rtmode"])
        self.assertEqual([x["symbol"] for x in module["runtime_definitions"]], ["pys_m_degrees", "pys_m_isclose", "pys_m_radians"])
        written = text.format_module(module)
        self.assertIn("\n  rtdef pys_m_degrees\n", written)
        parsed = text.parse_module(written)
        self.assertEqual(text.format_module(parsed), written)
        lowered = text.compile_module(parsed)
        self.assertTrue(lowered == llvm, text.first_difference(llvm, lowered) if lowered != llvm else "")
        # (a runtime function the module defines is not declared where another one calls it:
        # without its rtdef, it would be)
        self.assertNotIn("declare double @pys_m_degrees", llvm)
        undefined = json.loads(json.dumps(parsed))
        undefined["runtime_definitions"] = [x for x in undefined["runtime_definitions"] if x["symbol"] != "pys_m_degrees"]
        self.assertIn("declare double @pys_m_degrees", text.compile_module(undefined))
        for change, expected in ((lambda m: m["runtime_definitions"].append({"symbol": "pys_none"}), "rtdef pys_none: no function @pys_none"),
                                 (lambda m: m["runtime_definitions"].append(dict(m["runtime_definitions"][0])), "defined twice"),
                                 (lambda m: m["attributes"].update(rtmode=False), "runtime definitions are runtime.py's module's")):
            with self.subTest(expected=expected):
                changed = json.loads(json.dumps(parsed))
                change(changed)
                with self.assertRaisesRegex(text.TextError, expected):
                    text.compile_module(changed)

    def test_state_left_out_of_the_text_changes_the_llvm(self):
        # (each of these is state lowering reads: without it, the module compiles to other LLVM,
        # which the round trip finds, or is refused)
        module, llvm = self.module("tests/programs/classes/inheritance_union_family.py")
        written = text.format_module(module)
        for what, change in (("a runtime declaration", lambda m: m["runtime"].pop()),
                             ("a string constant", lambda m: m["constants"].pop(0)),
                             ("a global", lambda m: m["globals"].pop()),
                             ("a class's struct", lambda m: m["classes"][next(c for c in m["classes"] if m["classes"][c]["fields"])]["fields"].pop()),
                             ("closed recursion", lambda m: [r["attributes"].update(closed=False) for r in m["functions"]]),
                             ("tuples returned by value", lambda m: [r["attributes"].update(tuplecalls=[]) for r in m["functions"]]),
                             ("an option", lambda m: m["attributes"]["opts"].remove("fieldtbaa"))):
            with self.subTest(what=what):
                changed = text.parse_module(written)
                change(changed)
                try:
                    lowered = text.compile_module(text.parse_module(text.format_module(changed)))
                except text.TextError:
                    continue
                self.assertNotEqual(lowered, llvm)

    def test_a_module_that_does_not_verify_is_not_lowered(self):
        # (compile runs the compiler's verifier on each function first: each change breaks one of
        # its rules, which the module printed from the program keeps, and nothing is lowered)
        unions, _ = self.module("tests/programs/classes/inheritance_union_family.py")
        empty, _ = self.module("tests/programs/containers/empty_containers.py")
        stack, _ = self.module("tests/programs/classes/builtin_list_as_param.py")

        def swap_tags(m):
            tags = m["attributes"]["unions"]
            first, second = list(tags)[:2]
            tags[first], tags[second] = tags[second], tags[first]

        def retype_hole(m):
            m["holes"][0]["type"] = "list[str]"

        def retype_parameter(m):
            next(r for r in m["functions"] if r["symbol"] == "@f.words.1")["parameters"][0]["type"] = "float"

        self.assertEqual((empty["holes"][0]["type"], stack["classes"]["Stack"]["builtin"]), ("list[int]", "list[int]"))
        for module, what, change, expected in (
                (unions, "no union tags", lambda m: m["attributes"].update(unions={}), "ubox needs matching tag and payload provenance"),
                (unions, "union tags swapped", swap_tags, "ubox needs matching tag and payload provenance"),
                (empty, "a hole's type", retype_hole, "list.new of hole 1 has type list[int], where its hole holds list[str]"),
                (empty, "a parameter's type", retype_parameter, "mem.store operand 1 reads %a0 as str, but it is float"),
                # (a class deriving from list[int] is read as one: the class view, Gen.bkind and bsub)
                (stack, "no builtin base", lambda m: m["classes"]["Stack"].update(builtin=""), "ptr.cmp operand 0 reads %t3 as opt[list[int]], but it is Stack"),
                (stack, "another builtin base", lambda m: m["classes"]["Stack"].update(builtin="list[str]"),
                 "ptr.cmp operand 0 reads %t3 as opt[list[int]], but it is Stack")):
            with self.subTest(what=what):
                changed = json.loads(json.dumps(module))
                change(changed)
                with self.assertRaisesRegex(text.TextError, r"^the module does not verify: @[^,]+, block [^:]+: " + re.escape(expected) + "$"):
                    text.compile_module(text.parse_module(text.format_module(changed)))

    def test_a_module_without_lowerings_state_is_refused(self):
        module, _ = self.module("tests/programs/exceptions/exc_as_rebind.py")
        for change, expected in (
                (lambda a: a.update(complete=False), "does not declare the state that lowering reads"),
                (lambda a: a.update(debuglines=True), "but no files or directory for them to name"),
                (lambda a: a["unsupported"].append("something new"), "something new")):
            with self.subTest(expected=expected):
                changed = json.loads(json.dumps(module))
                change(changed["attributes"])
                self.assertTrue(any(expected in problem for problem in text.refusals(changed)), text.refusals(changed))
                with self.assertRaisesRegex(text.TextError, "cannot compile the module: .*" + expected.replace("(", r"\(")):
                    text.compile_module(changed)
        # (a module written by hand declares none of lowering's state: a module's functions alone
        # print, but do not compile)
        with self.assertRaisesRegex(text.TextError, "does not declare the state that lowering reads"):
            text.compile_module(text.parse_module("module version=4 {\n}\n"))
        # (a snapshot of some functions, --function, compiles none of them)
        report, snapshot, _ = self.inspections["tests/programs/exceptions/exc_as_rebind.py"]
        some = dict(snapshot, functions=snapshot["functions"][:1])
        self.assertTrue(any("functions" in problem for problem in text.refusals(text.module_from_snapshot(some))))

    def test_compile_rejects_what_lowering_cannot_take(self):
        module, _ = self.module("tests/programs/containers/empty_containers.py")
        for change, expected in ((lambda m: m["runtime"].append({"key": "no.such"}), "runtime no.such: no RUNTIME entry"),
                                 (lambda m: m["runtime_data"].append({"symbol": "pys_none"}), "rtdata pys_none: no RTDATA entry"),
                                 (lambda m: m["holes"].pop(0), "holes are numbered from 1, in order")):
            with self.subTest(expected=expected):
                changed = json.loads(json.dumps(module))
                change(changed)
                with self.assertRaisesRegex(text.TextError, expected):
                    text.compile_module(changed)


class LocalDefinitionTests(unittest.TestCase):
    # The flag shares the local's number. The omitted None parameter still occupies position 0.
    MODULE = """module version=4 complete {
}
function @read(nothing: None, x: int) -> int {
  %z.1 = slot name=z : int
  %z.def.1 = slot name=z kind=1 : bool
entry:
  ret(int %a1)
}
function @main.init() -> None {
entry:
  ret.none
}
"""

    def test_verifier_and_compiler_reject_undefined_parameters_and_duplicate_slots(self):
        for old, new, message in (
                ("%a1", "%a2", "parameter %a2"),
                ("%a1", "%a0", "parameter %a0"),
                ("%a1", "%a01", "parameter %a01"),
                ("ret(int %a1)", "mem.store(&dyn %idret, dyn null)\n  ret(int %a1)", "parameter %idret"),
                ("ret(int %a1)", "mem.store(&dyn null, dyn %aid1)\n  ret(int %a1)", "parameter %aid1"),
                ("%z.def.1 = slot name=z kind=1 : bool", "%z.1 = slot name=z : int", "slot %z.1")):
            with self.subTest(new=new):
                changed = self.MODULE.replace(old, new)
                problems = text.verify_errors(changed)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(message, problems[0])
                with self.assertRaisesRegex(text.TextError, "does not verify: .*" + re.escape(message)):
                    text.compile_module(text.parse_module(changed))

    def test_distinct_slots_and_passed_parameters_verify(self):
        self.assertEqual(text.verify_errors(self.MODULE), [])
        llvm = text.compile_module(text.parse_module(self.MODULE))
        self.assertIn("ret i64 %a1", llvm)
        self.assertIn("%z.1 = alloca i64", llvm)
        self.assertIn("%z.def.1 = alloca i1", llvm)

    def test_llvm_accepts_the_verified_function(self):
        from src.pystachy_compiler.driver import llvm_dir
        assembler = shutil.which("llvm-as", path=llvm_dir() or None)
        if not assembler:
            self.skipTest("LLVM assembly requires llvm-as")
        llvm = text.compile_module(text.parse_module(self.MODULE))
        result = subprocess.run([assembler, "-o", os.devnull, "-"], input=llvm.encode("latin-1"),
                                capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_identity_parameters_follow_the_modules_dynamic_abi(self):
        module = self.MODULE.replace("complete", "complete dynamic").replace(
            "  ret(int %a1)", "  mem.store(&dyn %idret, dyn %aid1)\n  ret(int %a1)")
        self.assertEqual(text.verify_errors(module), [])
        llvm = text.compile_module(text.parse_module(module))
        self.assertIn("ptr %aid1, ptr %idret", llvm)
        for source in (module.replace(" dynamic", ""), module.replace(" -> int {", " -> int export {")):
            with self.subTest(source=source):
                problems = text.verify_errors(source)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("parameter %idret", problems[0])


class LoweringTextTests(unittest.TestCase):
    """The declarations and attributes that hold lowering's state print and read back."""

    MODULE = """module version=4 complete opts=[fieldtbaa tupleret] exceptions protocol dynamic promoting extension=fast debuglines directory=/work plain=[gen[int]] weakrefs=[Point] ids=[id] objects=[Point:0 "odd name":1] compared=[Point] hashed=[Point] unequal=[Point] crossed=["odd name"] unions=[int:1 str:2 Point:3] globaltypes=[p:Point n:int] recursive=[Tree:list[rec[Tree]]] excclasses=[Box] {
  class Point tag=1 fields=[" class":int x:int] module=m origin=Box
  class Box template exception=ValueError excsecond=OSError
  class "odd name" builtin=list[int] excluded bad="cannot be compiled"
  hole 1 type=dict[str,int]
  hole 2
  global @g.p type=Point
  global @g.n type=int
  root @g.p
  root "getelementptr inbounds ({i64, ptr}, ptr @g.big, i32 0, i32 1)"
  const @s.0 kind=string text=" "
  const @s.1 kind=string
  const @tc.0 kind=tuple text=tuple[int,str] refs=["" ""] items=(int 1, str @s.0)
  const @dt.Point kind=dyntype refs=[@s.0 @s.1 null] items=(int 8, int 0, int 0)
  runtime list.append
  runtime write
  rtdata pys_dyn_none_box
  extern @f.c_puts symbol=@f.c_puts params=[str] result=int c csym=@puts library=libc.so.6 ctypes=[str] cret=c_int
  extern @f.provided symbol=@f.provided params=[int int] result=None provided
  keykind dict[str,int] kind=1
  keykind set[tuple[int,int]] kind="ptrtoint (ptr @s.1 to i64)" built="ptrtoint (ptr getelementptr (i8, ptr @s.1, i64 2) to i64)"
  file 0 path=m.py
  file 1 path="lib/odd name.py"
  entry @f.go
}

function @f.go(n: int) -> int effects=R name=go class=Point decorator=staticmethod nullable module=m kind=lambda export pyexport extern gret=dyn rdepth=%t3 casts=[4 9] ownedcells=[0 2] closed tupleret=2 tupleconst tuplecalls=[%t5 %t7] line=12 {
entry:
  ret(int %a0)
}
"""

    def test_a_written_module_with_every_declaration_reads_and_prints_unchanged(self):
        module = text.parse_module(self.MODULE)
        self.assertEqual(text.format_module(module), self.MODULE)
        self.assertEqual(text.module_roundtrip_errors(module), [])
        self.assertEqual(module["attributes"]["objects"], {"Point": 0, "odd name": 1})
        self.assertEqual(module["attributes"]["crossed"], ["odd name"])
        self.assertEqual(module["holes"], [{"number": "1", "type": "dict[str,int]"}, {"number": "2", "type": ""}])
        self.assertEqual(module["roots"][1]["value"], "getelementptr inbounds ({i64, ptr}, ptr @g.big, i32 0, i32 1)")
        self.assertEqual(module["constants"][2], {"name": "@tc.0", "kind": "tuple", "text": "tuple[int,str]", "refs": ["", ""],
                                                  "items": [{"value": "1", "type": "int"}, {"value": "@s.0", "type": "str"}]})
        self.assertEqual(module["constants"][1], {"name": "@s.1", "kind": "string", "text": "", "refs": [], "items": []})
        self.assertEqual(module["externs"][1], {"key": "@f.provided", "symbol": "@f.provided", "params": ["int", "int"], "result": "None",
                                                "provided": True, "c": False, "csym": "", "library": "", "ctypes": [], "cret": "",
                                                "at": False, "direct": False, "declare": False, "dynamic": False, "narrow": False})
        self.assertEqual(module["classes"]["Box"]["template"], True)
        self.assertEqual(module["classes"]["Box"]["exception"], "ValueError")
        # (what the verifier reads beyond the declarations, and of each class: verifier_state)
        a = module["attributes"]
        self.assertEqual((a["unions"], a["excclasses"]), ({"int": 1, "str": 2, "Point": 3}, ["Box"]))
        self.assertEqual(a["globaltypes"], [{"name": "p", "type": "Point"}, {"name": "n", "type": "int"}])
        self.assertEqual(a["recursive"], [{"name": "Tree", "type": "list[rec[Tree]]"}])
        self.assertEqual((a["weakrefs"], a["ids"]), (["Point"], ["id"]))
        self.assertEqual([module["classes"][c][k] for c, k in (("Point", "origin"), ("Box", "excsecond"), ("odd name", "builtin"),
                                                                ("odd name", "excluded"), ("odd name", "bad"))],
                         ["Box", "OSError", "list[int]", True, "cannot be compiled"])
        g = text.gen_for(text.to_ifn(module["functions"][0]), text.class_infos(module), module=module)
        self.assertEqual((g.utags, g.gtypes, g.recursive, g.xcls), (a["unions"], {"p": "Point", "n": "int"}, {"Tree": "list[rec[Tree]]"}, {"Box": True}))
        self.assertEqual((g.bkind("odd name"), g.bsub, g.classes["Point"].origin, g.classes["Box"].excsecond), ("list", {"odd name": "list[int]"}, "Box", "OSError"))
        self.assertEqual((g.classes["odd name"].excluded, g.classes["odd name"].bad, g.dyntypes), (True, "cannot be compiled", {}))
        attributes = module["functions"][0]["attributes"]
        self.assertEqual(attributes, {"name": "go", "class": "Point", "decorator": "staticmethod", "nullable": True, "module": "m",
                                      "kind": "lambda", "export": True, "pyexport": True, "extern": True, "gret": "dyn",
                                      "rdepth": "%t3", "casts": [4, 9], "ownedcells": [0, 2], "closed": True, "tupleret": 2, "tupleconst": True,
                                      "tuplecalls": ["%t5", "%t7"], "line": 12})
        self.assertEqual(module["source_files"], [{"number": "0", "path": "m.py"}, {"number": "1", "path": "lib/odd name.py"}])
        self.assertEqual((module["attributes"]["debuglines"], module["attributes"]["directory"]), (True, "/work"))
        self.assertEqual((module["attributes"]["extension"], module["entries"]), ("fast", [{"function": "@f.go"}]))
        # (the function's FnInfo and IFn hold its attributes, and give them back)
        fn = text.to_ifn(module["functions"][0])
        self.assertEqual((fn.f.name, fn.f.cls, fn.f.deco, fn.f.node.kind, fn.f.node.line, fn.rdepth, fn.casts, fn.n), ("go", "Point", "staticmethod", "lambda", 12, "%t3", [4, 9], 9))
        # (a generator's tables, and its line tables' definition lines: function_attributes gives none without it)
        self.assertEqual(text.function_attributes(fn), dict(attributes, closed=False, tupleret=0, tupleconst=False, tuplecalls=[], line=0))
        # (each string a constant may hold: its characters are its bytes)
        every = {"name": "@s.9", "kind": "string", "text": "".join(chr(c) for c in range(256)), "refs": [], "items": []}
        line = text.declaration_text("const", "@s.9", every)
        self.assertEqual(text.read_declaration(line)[2], every)

    def test_malformed_declarations_are_rejected_with_their_line(self):
        for old, new, expected in (
                ("  global @g.n type=int\n", "  global @g.n\n", "line 8: global @g.n needs type="),
                ("  root @g.p\n", "  root @g.p type=x\n", "line 9: unknown root field 'type'"),
                ("  hole 2\n", "  hole 2 type=\"\"\n", "line 6: hole field type is omitted where it holds its default"),
                ("items=(int 1, str @s.0)", "items=(int 1 str @s.0)", "line 13: expected ', '"),
                ("items=(int 1, str @s.0)", "items=()", "line 13: expected an atom"),
                (" c csym=@puts", " c=1 csym=@puts", "line 18: extern field c is a flag, written bare"),
                ("  runtime write\n", "  runtime write\n  runtime write\n", "line 17: runtime write is declared twice"),
                ("  global @g.p type=Point\n", "  global @g.p type=Point\n  hole 3\n", "line 8: a hole after the globals"),
                ("version=4 complete opts", "version=4 complete complete opts", "line 1: module field complete is repeated"),
                ("version=4 complete opts", "version=4 opts=[x] complete opts", "line 1: module field complete must come before opts"),
                ("version=4 complete opts", "version=4 sort=1 opts", "line 1: unknown module field 'sort'"),
                ("version=4 complete opts", "version=4 complete=1 opts", "line 1: module field complete is a flag, written bare"),
                ("objects=[Point:0", "objects=[Point:x", "line 1: objects=[ needs an integer after Point:")):
            with self.subTest(expected=expected):
                changed = self.MODULE.replace(old, new, 1)
                self.assertNotEqual(changed, self.MODULE)
                with self.assertRaises(text.TextError) as raised:
                    text.parse(changed)
                self.assertIn(expected, str(raised.exception))


if __name__ == "__main__":
    unittest.main()
