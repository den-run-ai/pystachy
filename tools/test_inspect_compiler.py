"""Black-box inspection contracts: real compilation, immutable snapshots and isolation."""
import hashlib
import json
import re
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "inspect_compiler.py"
PIPELINE_STAGES = ["prepare", "discover", "analyze", "optimize", "finalize", "lower"]
LOOP = """def total(values: list[int]) -> int:
    result = 0
    for value in values:
        result += value
    return result

print(total([1, 2, 3]))
"""
ALLOCATIONS = """class Scalar:
    def __init__(self, value: int):
        self.value = value

class Reference:
    def __init__(self, value: Scalar):
        self.value = value

def cost(value: int) -> int:
    scalar = Scalar(value)
    reference = Reference(scalar)
    values = [reference.value.value]
    return values[0] ** 2

print(cost(3))
"""


class InspectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith("PYSTACHY_")}
        self.env["PYSTACHY_IRCHECK"] = "1"
        self.env["PYSTACHY_HOME"] = str(ROOT)

    def source(self, text, name="program.py"):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def inspect(self, path, output="report", args=(), env=None):
        destination = self.directory / output
        completed = subprocess.run(
            [sys.executable, str(TOOL), str(path), "--output", str(destination), *args],
            cwd=ROOT, env=self.env if env is None else env, capture_output=True,
            text=True, timeout=40,
        )
        return completed, destination

    def ordinary_ir(self, path, env=None):
        return subprocess.run(
            [sys.executable, str(ROOT / "pystachy.py"), "ir", str(path)],
            cwd=ROOT, env=self.env if env is None else env, capture_output=True,
            timeout=40,
        )

    def report(self, destination):
        return json.loads((destination / "report.json").read_text(encoding="utf-8"))

    def snapshot(self, destination, stage):
        return json.loads((destination / f"{stage}.json").read_text(encoding="utf-8"))

    @staticmethod
    def operations(function):
        return function["slots"] + [operation for block in function["blocks"]
                                    for operation in block["operations"]]

    def named_function(self, snapshot, name):
        functions = [function for function in snapshot["functions"] if function["name"] == name]
        self.assertEqual(len(functions), 1, [function["name"] for function in snapshot["functions"]])
        return functions[0]

    def test_observation_preserves_exact_llvm_and_does_not_execute_program(self):
        marker = self.directory / "must-not-exist.txt"
        program = self.source(LOOP + f"with open({str(marker)!r}, 'w') as stream:\n    stream.write('ran')\n")
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        completed, destination = self.inspect(program)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse(marker.exists(), "inspection executed the submitted program")
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
        self.assertTrue((destination / "typed-before.json").is_file())
        self.assertTrue((destination / "typed-after.json").is_file())
        report = self.report(destination)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["diagnostics"], [])
        self.assertTrue(report["compiler"]["hosted"])
        self.assertTrue(report["verification"]["requested"])
        self.assertTrue(report["verification"]["completed"])
        self.assertGreater(report["verification"]["calls"], 0)
        self.assertEqual(report["input"]["sha256"], hashlib.sha256(program.read_bytes()).hexdigest())
        pipeline = report["attempts"][-1]["pipeline"]
        self.assertEqual(pipeline["completed_stages"], PIPELINE_STAGES)
        self.assertEqual((pipeline["stage"], pipeline["active_stage"], pipeline["status"]), ("lower", None, "completed"))
        self.assertEqual(pipeline["stages"], [{"name": name, "status": "completed"} for name in PIPELINE_STAGES])
        boundary = report["attempts"][-1]["dynamic_boundary"]
        self.assertFalse(boundary["dynamic_any_enabled"])
        self.assertEqual(boundary["tracked_modules"], [])
        for footprint in boundary["footprints"].values():
            self.assertEqual(footprint["status"], "completed")
            self.assertEqual(footprint["totals"]["dynamic_operations"], {})
            self.assertEqual(footprint["totals"]["dynamic_runtime_calls"], {})
            self.assertEqual(footprint["totals"]["numeric_companion_slots"], 0)
            self.assertEqual(footprint["totals"]["numeric_generation_slots"], 0)

    def test_typed_after_only_skips_pass_records_not_the_final_snapshot(self):
        # The Lean corpus check's mode: the same LLVM, typed-after snapshot and descriptor
        # table, without the typed-before snapshot, pass records or diffs.
        program = self.source("# pystachy: dynamic-any\nfrom typing import Any\n" + LOOP
                              + "x: Any = 2.5\nif isinstance(x, float):\n    print(x + 1.0)\n")
        full, complete = self.inspect(program, "complete")
        self.assertEqual(full.returncode, 0, full.stderr)
        light, quick = self.inspect(program, "quick", ("--typed-after-only",))
        self.assertEqual(light.returncode, 0, light.stderr)
        self.assertEqual(self.snapshot(quick, "typed-after"), self.snapshot(complete, "typed-after"))
        self.assertTrue(self.snapshot(quick, "typed-after")["dynamic_types"] is not None)
        self.assertEqual((quick / "llvm.ll").read_bytes(), (complete / "llvm.ll").read_bytes())
        self.assertFalse((quick / "typed-before.json").exists())
        self.assertFalse((quick / "passes").exists() or (quick / "program-passes").exists())
        report, reference = self.report(quick), self.report(complete)
        self.assertEqual((report["status"], report["passes"], report["program_passes"]), ("ok", [], []))
        self.assertGreater(len(reference["passes"]), 0)
        self.assertEqual((report["settings"]["captures"], reference["settings"]["captures"]), ("typed-after", "all"))
        self.assertEqual([stage["status"] for stage in report["stages"]], ["skipped", "completed", "completed"])
        self.assertEqual(report["attempts"][-1]["dynamic_boundary"], reference["attempts"][-1]["dynamic_boundary"])
        self.assertEqual(report["attempts"][-1]["pipeline"], reference["attempts"][-1]["pipeline"])

    def test_allocation_reasons_keep_source_evidence_and_exact_llvm(self):
        program = self.source(ALLOCATIONS)
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        plain, reference = self.inspect(program, "plain", ("--typed-after-only", "--function", "cost"))
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertNotIn("allocations", self.report(reference)["attempts"][-1])
        completed, destination = self.inspect(program, args=("--allocation-reasons", "--function", "cost", "--typed-after-only"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
        report = self.report(destination)
        observed = report["attempts"][-1]["allocations"]
        self.assertEqual((observed["status"], observed["stage"]), ("completed", "finalize"))
        fixed = {site["location"]["line"]: site for site in observed["sites"] if site["operation"] == "alloc.fixed"}
        scalar_line = ALLOCATIONS.splitlines().index("    scalar = Scalar(value)") + 1
        reference_line = ALLOCATIONS.splitlines().index("    reference = Reference(scalar)") + 1
        self.assertEqual(fixed[scalar_line]["code"], "PYSALLOC001")
        self.assertEqual(fixed[scalar_line]["evidence"]["reference_free"], True)
        self.assertEqual(fixed[scalar_line]["allocator"], "pys_new")
        self.assertEqual(fixed[reference_line]["code"], "PYSALLOC002")
        self.assertEqual(fixed[reference_line]["evidence"]["reference_free"], False)
        self.assertEqual(fixed[reference_line]["allocator"], "pys_alloc")
        self.assertEqual([item["name"] for item in fixed[reference_line]["evidence"]["non_scalar_fields"]], ["value"])
        self.assertTrue(all(site["function"] == "cost" and site["location"]["file"] == str(program) for site in observed["sites"]))
        runtime = [site for site in observed["sites"] if site["operation"] == "rt"]
        self.assertTrue(any(site["evidence"]["runtime_key"].startswith("list.new") for site in runtime))
        self.assertFalse(any(site["evidence"]["runtime_key"] == "pow" for site in runtime), "pow's declared R effect is not an A effect")
        self.assertTrue(all(site["code"] == "PYSALLOC006" and "A" in site["evidence"]["declared_effects"].split() for site in runtime))
        self.assertIn(f"{program}:{scalar_line}: PYSALLOC001", completed.stdout)
        self.assertIn("not measured", observed["scope"])
        self.assertNotIn("allocations", self.snapshot(destination, "typed-after"))
        self.assertEqual(self.snapshot(destination, "typed-after"), self.snapshot(reference, "typed-after"))

    def test_allocation_reasons_follow_disabled_elision_and_function_filter(self):
        program = self.source(ALLOCATIONS)
        env = self.env | {"PYSTACHY_OPT": "-allocelide"}
        completed, destination = self.inspect(program, args=("--allocation-reasons", "--function", "cost"), env=env)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        sites = self.report(destination)["attempts"][-1]["allocations"]["sites"]
        fixed = [site for site in sites if site["operation"] == "alloc.fixed"]
        self.assertEqual(len(fixed), 2)
        self.assertTrue(all(site["code"] == "PYSALLOC003" and site["allocator"] == "pys_alloc" for site in fixed))
        self.assertTrue(all(site["evidence"]["allocelide_enabled"] is False for site in fixed))
        ordinary = self.ordinary_ir(program, env)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
        empty, filtered = self.inspect(program, "filtered", ("--allocation-reasons", "--function", "no_matching_function"))
        self.assertEqual(empty.returncode, 0, empty.stderr)
        observation = self.report(filtered)["attempts"][-1]["allocations"]
        self.assertEqual((observation["status"], observation["sites"]), ("completed", []))
        self.assertNotIn("PYSALLOC", empty.stdout)

    def test_allocation_reasons_distinguish_aggregate_tuple_returns(self):
        program = self.source("def pair(value: int) -> tuple[int, int]:\n    return value, value + 1\n\na, b = pair(2)\nprint(a + b)\n")
        completed, destination = self.inspect(program, args=("--allocation-reasons", "--function", "pair", "--stop-after", "finalize"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        observed = self.report(destination)["attempts"][-1]["allocations"]
        fixed = [site for site in observed["sites"] if site["operation"] == "alloc.fixed"]
        self.assertEqual(len(fixed), 1)
        self.assertEqual((fixed[0]["code"], fixed[0]["allocator"]), ("PYSALLOC005", None))
        self.assertEqual(fixed[0]["location"]["line"], 2)
        self.assertTrue(fixed[0]["evidence"]["tuple_return_body"])
        self.assertFalse(fixed[0]["evidence"]["runtime_two_word_result"])
        self.assertIn("wrapper", fixed[0]["message"])
        disabled, fallback = self.inspect(program, "disabled", ("--allocation-reasons", "--function", "pair", "--stop-after", "finalize"),
                                          env=self.env | {"PYSTACHY_OPT": "-tupleret"})
        self.assertEqual(disabled.returncode, 0, disabled.stderr)
        sites = self.report(fallback)["attempts"][-1]["allocations"]["sites"]
        self.assertEqual([site["code"] for site in sites if site["operation"] == "alloc.fixed"], ["PYSALLOC001"])

    def test_allocation_reasons_belong_only_to_finalized_retry(self):
        program = self.source(ALLOCATIONS + "total = 0\ndef add(value: float) -> None:\n    global total\n    total += value\nadd(1.5)\nprint(total)\n")
        completed, destination = self.inspect(program, args=("--allocation-reasons", "--stop-after", "finalize"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        attempts = self.report(destination)["attempts"]
        self.assertGreater(len(attempts), 1)
        for attempt in attempts[:-1]:
            self.assertEqual(attempt["status"], "retry")
            self.assertEqual((attempt["allocations"]["status"], attempt["allocations"]["sites"]), ("unavailable", []))
        self.assertEqual(attempts[-1]["allocations"]["status"], "completed")
        fixed = [site for site in attempts[-1]["allocations"]["sites"] if site["operation"] == "alloc.fixed"]
        self.assertEqual(len(fixed), 2)

    def test_allocation_reasons_include_hidden_identity_storage(self):
        program = self.source("# pystachy: dynamic-any\n" + ALLOCATIONS)
        completed, destination = self.inspect(program, args=("--allocation-reasons", "--function", "cost"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        sites = self.report(destination)["attempts"][-1]["allocations"]["sites"]
        scalar = next(site for site in sites if site["operation"] == "alloc.fixed" and site["evidence"]["representation"] == "Scalar")
        self.assertEqual(scalar["code"], "PYSALLOC002")
        self.assertFalse(scalar["evidence"]["reference_free"])
        self.assertGreater(scalar["evidence"]["numeric_identity_slots"], 0)
        self.assertEqual(scalar["evidence"]["non_scalar_fields"], [])
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)

    def test_allocation_reasons_keep_runtime_mode_policy(self):
        program = self.source("def pys_probe(value: int) -> str:\n    return str((value, value + 1))\n")
        completed, destination = self.inspect(program, args=("--allocation-reasons", "--runtime"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        sites = self.report(destination)["attempts"][-1]["allocations"]["sites"]
        fixed = [site for site in sites if site["operation"] == "alloc.fixed"]
        self.assertEqual(len(fixed), 1)
        self.assertEqual((fixed[0]["code"], fixed[0]["allocator"]), ("PYSALLOC004", "pys_alloc"))
        self.assertTrue(fixed[0]["evidence"]["reference_free"])
        self.assertTrue(fixed[0]["evidence"]["runtime_mode"])
        ordinary = subprocess.run([sys.executable, str(ROOT / "pystachy.py"), "rt", str(program)],
                                  cwd=ROOT, env=self.env, capture_output=True, timeout=40)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)

    def test_allocation_reasons_distinguish_runtime_two_word_abi_returns(self):
        program = self.source("import _rt\n\ndef pys_big_from_float(d: float) -> tuple[int, _rt.Ptr]:\n    return 0, _rt.nil()\n")
        for option in ("", "-tupleret"):
            with self.subTest(optimization=option):
                env = self.env | {"PYSTACHY_OPT": option}
                completed, destination = self.inspect(program, "runtime-two-words" + option,
                                                      ("--allocation-reasons", "--runtime"), env=env)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                sites = self.report(destination)["attempts"][-1]["allocations"]["sites"]
                fixed = [site for site in sites if site["operation"] == "alloc.fixed"]
                self.assertEqual(len(fixed), 1)
                self.assertEqual((fixed[0]["code"], fixed[0]["allocator"]), ("PYSALLOC005", None))
                self.assertIn("runtime ABI returns its two words directly", fixed[0]["message"])
                self.assertTrue(fixed[0]["evidence"]["runtime_two_word_result"])
                ordinary = subprocess.run([sys.executable, str(ROOT / "pystachy.py"), "rt", str(program)],
                                          cwd=ROOT, env=env, capture_output=True, timeout=40)
                self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
                llvm = (destination / "llvm.ll").read_bytes()
                self.assertEqual(llvm, ordinary.stdout)
                bodies = re.findall(r"(?ms)^define [^\n]+@(?:v\.)?pys_big_from_float\([^\n]*\) \{\n.*?^\}", llvm.decode())
                self.assertEqual(len(bodies), 2)
                for body in bodies:
                    self.assertNotRegex(body, r"\b(?:call|invoke)\b[^\n]*@pys_(?:alloc|new)\(")

    def test_allocation_reasons_keep_imported_instruction_locations(self):
        support = self.source(ALLOCATIONS, "allocation_support.py")
        program = self.source("from allocation_support import cost\nprint(cost(4))\n")
        completed, destination = self.inspect(program, args=("--allocation-reasons", "--function", "cost"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        sites = self.report(destination)["attempts"][-1]["allocations"]["sites"]
        self.assertTrue(sites)
        self.assertTrue(all(site["location"]["file"] == str(support) for site in sites))
        fixed = [site for site in sites if site["operation"] == "alloc.fixed"]
        self.assertEqual([site["location"]["line"] for site in fixed], [10, 11])

    def test_guard_evidence_keeps_nullcheck_inputs_but_typed_after_only_records_no_passes(self):
        # (the Lean report's mode: each nullcheck's input and output are in the snapshot)
        program = self.source(LOOP)
        full, complete = self.inspect(program, "complete", ("--guard-evidence",))
        self.assertEqual(full.returncode, 0, full.stderr)
        light, quick = self.inspect(program, "quick", ("--typed-after-only", "--guard-evidence"))
        self.assertEqual(light.returncode, 0, light.stderr)
        snapshot = self.snapshot(quick, "typed-after")
        self.assertEqual(snapshot, self.snapshot(complete, "typed-after"))
        self.assertGreater(len(snapshot["nullcheck_evidence"]), 0)
        self.assertFalse((quick / "passes").exists())
        self.assertEqual(self.report(quick)["passes"], [])
        self.assertTrue(any(item["name"] == "nullcheck" for item in self.report(complete)["passes"]))

    def test_finalized_inspection_preserves_snapshots_and_driver_retries(self):
        # (a field that __init__ types int, which a method template then gives a float: a join
        # that the program is still compiled again for, unlike a local's or a global's)
        retry = ("class Total:\n    def __init__(self, value: int) -> None:\n        self.value = value\n"
                 "    def add(self, value):\n        self.value = value\n"
                 "t = Total(0)\nt.add(1.5)\nprint(t.value)\n")
        for label, source in (("ordinary", LOOP), ("retry", retry)):
            with self.subTest(source=label):
                program = self.source(source)
                options = ("--typed-after-only", "--guard-evidence")
                full, complete = self.inspect(program, label + "-full", options)
                typed, retained = self.inspect(program, label + "-typed", options + ("--stop-after", "finalize"))
                self.assertEqual(full.returncode, 0, full.stderr)
                self.assertEqual(typed.returncode, 0, typed.stderr)
                self.assertEqual(self.snapshot(retained, "typed-after"), self.snapshot(complete, "typed-after"))
                report = self.report(retained)
                reference = self.report(complete)
                self.assertEqual(report["status"], "ok")
                self.assertEqual(report["settings"]["stop_after"], "finalize")
                self.assertTrue(report["verification"]["completed"])
                self.assertNotIn("llvm", report["artifacts"])
                self.assertFalse((retained / "llvm.ll").exists())
                self.assertEqual(report["stages"][-1], {"name": "llvm", "status": "skipped", "artifact": None})
                self.assertEqual(report["attempts"][:-1], reference["attempts"][:-1])
                pipeline = report["attempts"][-1]["pipeline"]
                self.assertEqual(pipeline["completed_stages"], PIPELINE_STAGES[:-1])
                self.assertEqual((pipeline["stage"], pipeline["active_stage"], pipeline["status"]), ("finalize", None, "completed"))
                self.assertEqual(pipeline["stages"][-1], {"name": "lower", "status": "unavailable"})
                if label == "retry":
                    self.assertGreater(len(report["attempts"]), 1, "the fixture is no longer compiled again")

    def test_finalized_inspection_preserves_real_hierarchy_retry(self):
        # Child's __init__ is a class template that derives from the specialization of Base its
        # super().__init__ makes; code that makes one first activates that hierarchy through
        # NeedHierarchy in discover. (A hierarchy that prepare's admission asks for is admitted
        # in place: program.py's gen_admit_program.)
        program = ROOT / "tests" / "programs" / "classes" / "template_subclass_template_init.py"
        options = ("--typed-after-only", "--guard-evidence")
        full, reference = self.inspect(program, "hierarchy-full", options)
        self.assertEqual(full.returncode, 0, full.stderr)
        output = self.directory / "hierarchy-finalized"
        output.mkdir()
        script = '''
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch
from src.pystachy_compiler.diagnostics import NeedHierarchy
from src.pystachy_compiler.gen import Gen
from tools.inspect_compiler import worker
discover = Gen.discover_program
attempts, retries = [], []
def observe_discover(gen, *args, **kwargs):
    attempts.append(gen)  # Retain each object so identity cannot be recycled.
    try:
        return discover(gen, *args, **kwargs)
    except NeedHierarchy:
        retries.append({"index": len(attempts), "stage": gen.pipeline.stage,
                        "active_stage": gen.pipeline.active,
                        "completed_stages": list(gen.pipeline.history)})
        raise
def forbidden(*args, **kwargs):
    raise AssertionError("backend executed during finalized hierarchy inspection")
args = argparse.Namespace(source=sys.argv[1], output=sys.argv[2], function="",
                          typed_after_only=True, guard_evidence=True, stop_after="finalize")
with (patch.object(Gen, "discover_program", observe_discover),
      patch.object(Gen, "lower_program", forbidden), patch.object(Gen, "lower_module", forbidden)):
    result = worker(args)
observed = {"attempts": len(attempts), "hierarchy_retries": retries,
            "fresh_attempts": len({id(gen) for gen in attempts}) == len(attempts)}
Path(sys.argv[2], "hierarchy-retries.json").write_text(json.dumps(observed), encoding="utf-8")
raise SystemExit(result)
'''
        typed = subprocess.run([sys.executable, "-c", script, str(program), str(output)],
                               cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=40)
        self.assertEqual(typed.returncode, 0, typed.stdout + typed.stderr)
        observed = json.loads((output / "hierarchy-retries.json").read_text(encoding="utf-8"))
        self.assertTrue(observed["hierarchy_retries"], "the fixture did not exercise NeedHierarchy")
        self.assertTrue(observed["fresh_attempts"])
        report = self.report(output)
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["diagnostics"], [])
        self.assertEqual(len(report["attempts"]), observed["attempts"])
        for retry in observed["hierarchy_retries"]:
            self.assertEqual((retry["stage"], retry["active_stage"], retry["completed_stages"]),
                             ("prepare", "discover", ["prepare"]))
            attempt = report["attempts"][retry["index"] - 1]
            self.assertEqual(attempt["status"], "retry")
            self.assertEqual((attempt["pipeline"]["stage"], attempt["pipeline"]["active_stage"],
                              attempt["pipeline"]["completed_stages"]), ("prepare", "discover", ["prepare"]))
            self.assertLess(retry["index"], report["attempts"][-1]["index"])
        successful = report["attempts"][-1]
        self.assertEqual(successful["status"], "completed")
        self.assertEqual(successful["pipeline"]["completed_stages"], PIPELINE_STAGES[:-1])
        self.assertEqual(self.snapshot(output, "typed-after")["attempt"], successful["index"])
        self.assertEqual(report["attempts"][:-1], self.report(reference)["attempts"][:-1])
        self.assertEqual((output / "typed-after.json").read_bytes(), (reference / "typed-after.json").read_bytes())
        self.assertNotIn("llvm", report["artifacts"])
        self.assertEqual(report["stages"][-1], {"name": "llvm", "status": "skipped", "artifact": None})
        self.assertFalse((output / "llvm.ll").exists())
        self.assertEqual((output / "compiler.stdout").read_bytes(), b"")

    def test_finalized_inspection_never_calls_backend(self):
        marker = self.directory / "executed.txt"
        program = self.source(LOOP + f"with open({str(marker)!r}, 'w') as stream:\n    stream.write('ran')\n")
        output = self.directory / "retained"
        output.mkdir()
        script = """
import argparse
from unittest.mock import patch
from src.pystachy_compiler.gen import Gen
from tools.inspect_compiler import worker
def forbidden(*args, **kwargs):
    raise AssertionError('backend executed during finalized inspection')
args = argparse.Namespace(source=SOURCE, output=OUTPUT, function='',
                          typed_after_only=True, guard_evidence=True, stop_after='finalize')
with patch.object(Gen, 'lower_program', forbidden), patch.object(Gen, 'lower_module', forbidden):
    raise SystemExit(worker(args))
""".replace("SOURCE", repr(str(program))).replace("OUTPUT", repr(str(output)))
        result = subprocess.run([sys.executable, "-c", script], cwd=ROOT, env=self.env,
                                capture_output=True, text=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.report(output)["status"], "ok")
        self.assertFalse((output / "llvm.ll").exists())
        self.assertFalse(marker.exists())

    def test_finalized_inspection_does_not_accept_rejected_source(self):
        program = self.source("print(unknown)\n")
        full, complete = self.inspect(program, "full-rejection")
        typed, retained = self.inspect(program, "typed-rejection", ("--stop-after", "finalize"))
        self.assertEqual((full.returncode, typed.returncode), (1, 1))
        report, reference = self.report(retained), self.report(complete)
        self.assertEqual(report["status"], "rejected")
        self.assertFalse(report["verification"]["completed"])
        self.assertEqual(report["diagnostics"], reference["diagnostics"])
        self.assertEqual(report["attempts"], reference["attempts"])
        self.assertFalse((retained / "typed-after.json").exists())

    def test_dynamic_boundary_records_transitive_graph_outside_snapshot_filter(self):
        self.source("def number(text: str) -> int:\n    return int(text)\n", "boundary_leaf.py")
        self.source("import boundary_leaf\ndef number(text: str) -> int:\n"
                    "    return boundary_leaf.number(text)\n", "boundary_middle.py")
        self.source("# pystachy: dynamic-any\nfrom typing import Any\nimport boundary_middle\n"
                    "def make(text: str) -> Any:\n    value = boundary_middle.number(text)\n"
                    "    return value\n", "boundary_dynamic.py")
        program = self.source("import boundary_dynamic\ndef ordinary(text: str) -> str:\n"
                              "    return text\nprint(ordinary('x'), boundary_dynamic.make('1000'))\n")
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        completed, destination = self.inspect(program, args=("--function", "ordinary"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
        attempt = self.report(destination)["attempts"][-1]
        boundary = attempt["dynamic_boundary"]
        modules = {module["name"]: module for module in boundary["modules"]}
        self.assertEqual(boundary["policy_status"], "observed")
        self.assertTrue(modules["boundary_dynamic"]["dynamic_any"])
        self.assertFalse(modules[""]["dynamic_any"])
        self.assertIn("boundary_middle", modules["boundary_dynamic"]["dependencies"])
        self.assertIn("boundary_leaf", modules["boundary_middle"]["dependencies"])
        # (every module of a program that uses dynamic Any tracks numeric identity: #1942)
        for name in ("", "boundary_dynamic", "boundary_middle", "boundary_leaf"):
            self.assertTrue(modules[name]["tracks_numeric_identity"])
        self.assertEqual(sorted(boundary["tracked_modules"]), sorted(modules))
        for stage in ("before", "after"):
            footprint = boundary["footprints"][stage]
            self.assertEqual(footprint["status"], "completed")
            self.assertGreater(footprint["totals"]["functions"], attempt["selected_functions"])
            self.assertGreater(footprint["totals"]["numeric_companion_slots"], 0)
            self.assertGreater(footprint["totals"]["numeric_generation_slots"], 0)
            self.assertTrue(footprint["totals"]["dynamic_runtime_calls"])
            self.assertEqual(len(self.snapshot(destination, "typed-" + stage)["functions"]), 1)

    def test_old_identity_inert_marker_compiles_once_and_tracks(self):
        # The identity-inert marker is an ordinary comment (#1942): a marked module tracks numeric
        # identity like every other module of the program, whatever its code observes
        safe = "def observe(text: str) -> str:\n    return text\n"
        unsafe = ("def observe(text: str) -> bool:\n    value = float(text)\n"
                  "    values = [value]\n    return value in values and values == [value]\n")
        program = self.source("# pystachy: dynamic-any\nimport boundary_inert\n"
                              "print(boundary_inert.observe('nan'))\n")
        for label, source in (("safe", safe), ("numeric list", unsafe),
                              ("python-int", "# pystachy: python-int\n" + safe)):
            with self.subTest(label=label):
                self.source("# pystachy: identity-inert\n" + source, "boundary_inert.py")
                ordinary = self.ordinary_ir(program)
                self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
                completed, destination = self.inspect(program, output=label.replace(" ", "-"))
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
                attempts = self.report(destination)["attempts"]
                self.assertEqual([attempt["status"] for attempt in attempts], ["completed"])
                boundary = attempts[0]["dynamic_boundary"]
                module = next(item for item in boundary["modules"] if item["name"] == "boundary_inert")
                self.assertTrue(module["tracks_numeric_identity"])
                self.assertEqual(module["promoting_int"], label == "python-int")
                for footprint in boundary["footprints"].values():
                    self.assertEqual(footprint["status"], "completed")
                    # (the numeric list's float has a companion box)
                    self.assertEqual(footprint["totals"]["numeric_companion_slots"] > 0, label == "numeric list")

    def test_typed_toml_callback_tracks_every_module_in_one_attempt(self):
        # Importing tomllib makes the program dynamic: its main module tracks numeric identity
        # too, and the program compiles once
        program = self.source("import tomllib\ndef parse_float(text: str) -> float:\n"
                              "    value = float(text)\n    return value\n"
                              "print(tomllib.loads('value = 1.5', parse_float=parse_float))\n")
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        completed, destination = self.inspect(program, args=("--function", "no_matching_function"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
        attempts = self.report(destination)["attempts"]
        self.assertEqual(len(attempts), 1)
        final = attempts[0]["dynamic_boundary"]
        main = next(m for m in final["modules"] if m["name"] == "")
        self.assertTrue(main["tracks_numeric_identity"])
        self.assertFalse(main["dynamic_any"])
        self.assertTrue(any(m["dynamic_any"] and m["tracks_numeric_identity"] and m["name"].startswith("tomllib")
                            for m in final["modules"]))
        self.assertEqual(attempts[0]["selected_functions"], 0)
        for footprint in final["footprints"].values():
            self.assertEqual(footprint["status"], "completed")

    def test_generator_holder_compiles_once(self):
        # An object holding a numeric generator, made by the main module and resumed by a dynamic
        # one: both track numeric identity, and the program compiles once
        self.source("# pystachy: dynamic-any\nfrom typing import Any\n\n\ndef first(x: Any) -> Any:\n"
                    "    a = next(x.it)\n    b = next(x.it)\n    return a + b\n", "genholder.py")
        program = self.source("from typing import Iterator\nfrom genholder import first\n\n\n"
                              "def count(n: int) -> Iterator[int]:\n    value = n + 1000\n"
                              "    yield value\n    yield value\n\n\nclass Holder:\n"
                              "    def __init__(self, n: int) -> None:\n        self.it = count(n)\n\n\n"
                              "print(first(Holder(7)))\n")
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        completed, destination = self.inspect(program, args=("--function", "no_matching_function"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
        attempts = self.report(destination)["attempts"]
        self.assertEqual(len(attempts), 1)
        boundary = attempts[0]["dynamic_boundary"]
        self.assertTrue(all(m["tracks_numeric_identity"] for m in boundary["modules"]))

    def test_library_intrinsics_keep_exact_llvm_when_observed(self):
        # The imported range adapter needs Loader's library-primitive parse context.
        # An observer must forward it as well as recording the source bytes.
        program = self.source("value = range(2, 11, 3)\nprint(len(value), value[1])\n")
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        completed, destination = self.inspect(program)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
        self.assertEqual(self.report(destination)["status"], "ok")

    def test_failed_lowering_keeps_boundary_footprints_partial(self):
        program = self.source(LOOP)
        destination = self.directory / "partial"
        destination.mkdir()
        script = '''
import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd() / "tools"))
import inspect_compiler
from src.pystachy_compiler.gen import Gen
def stopped_lowering(gen, fn):
    raise RuntimeError("test stops lowering after typed IR capture")
Gen.lower = stopped_lowering
raise SystemExit(inspect_compiler.worker(argparse.Namespace(
    source=sys.argv[1], output=sys.argv[2], function="no_matching_function")))
'''
        completed = subprocess.run([sys.executable, "-c", script, str(program), str(destination)],
                                   cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=40)
        self.assertEqual(completed.returncode, 2, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["status"], "error")
        attempt = report["attempts"][-1]
        self.assertEqual(attempt["status"], "failed")
        pipeline = attempt["pipeline"]
        self.assertEqual(pipeline["completed_stages"], PIPELINE_STAGES[:-1])
        self.assertEqual((pipeline["stage"], pipeline["active_stage"], pipeline["status"]), ("finalize", "lower", "partial"))
        self.assertTrue(all(stage["status"] == "partial" for stage in pipeline["stages"]))
        for footprint in attempt["dynamic_boundary"]["footprints"].values():
            self.assertEqual(footprint["status"], "partial")
            self.assertGreater(footprint["totals"]["functions"], 0)
        snapshot = self.snapshot(destination, "typed-after")
        self.assertEqual((snapshot["status"], snapshot["functions"]), ("partial", []))

    def test_finalized_snapshot_precedes_backend_mutation(self):
        program = self.source("# pystachy: dynamic-any\nfrom typing import Any\n"
                              "class Box:\n    def __init__(self, value: int):\n        self.value = value\n"
                              "def name(value: Any) -> str:\n    return type(value).__name__\n"
                              + LOOP + "print(Box(5).value, name(Box(5)))\n")
        completed, reference = self.inspect(program, "reference", ("--guard-evidence", "--allocation-reasons"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        destination = self.directory / "mutated"
        destination.mkdir()
        script = '''
import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd() / "tools"))
import inspect_compiler
from src.pystachy_compiler.gen import Gen
def mutate_backend(gen, fn):
    for function in gen.fns:
        function.blocks.clear()
    gen.classes.clear()
    gen.holes.clear()
    raise RuntimeError("test destroys backend inputs after finalization")
Gen.lower = mutate_backend
raise SystemExit(inspect_compiler.worker(argparse.Namespace(
    source=sys.argv[1], output=sys.argv[2], function="", guard_evidence=True, allocation_reasons=True)))
'''
        stopped = subprocess.run([sys.executable, "-c", script, str(program), str(destination)],
                                 cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=40)
        self.assertEqual(stopped.returncode, 2, stopped.stderr)
        snapshot = self.snapshot(destination, "typed-after")
        expected = self.snapshot(reference, "typed-after")
        self.assertEqual(snapshot.pop("status"), "partial")
        self.assertEqual(expected.pop("status"), "completed")
        self.assertEqual(snapshot, expected)
        self.assertGreater(len(snapshot["functions"]), 1)
        self.assertTrue(snapshot["class_layouts"])
        self.assertTrue(snapshot["dynamic_layouts"])
        observed = self.report(destination)["attempts"][-1]["allocations"]
        expected = self.report(reference)["attempts"][-1]["allocations"]
        self.assertEqual(observed.pop("status"), "partial")
        self.assertEqual(expected.pop("status"), "completed")
        self.assertEqual(observed, expected)
        self.assertTrue(observed["sites"])

    def test_same_operation_count_rewrite_has_immutable_snapshots_and_real_diff(self):
        program = self.source(LOOP)
        completed, destination = self.inspect(program, args=("--function", "total"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        before = self.named_function(self.snapshot(destination, "typed-before"), "total")
        after = self.named_function(self.snapshot(destination, "typed-after"), "total")
        self.assertTrue(any(op["op"] == "rt" and op["text"] == "list.get"
                            for op in self.operations(before)))
        self.assertTrue(any(op["op"] == "list.load" for op in self.operations(after)))
        self.assertFalse(any(op["op"] == "list.load" for op in self.operations(before)),
                         "the before snapshot retained mutable IR objects")
        self.assertEqual(before["location"], {"file": str(program), "line": 1,
                                             "column": None, "precision": "function"})
        self.assertEqual(before["parameters"][0]["type"], "list[int]")
        self.assertEqual(before["return_type"], "int")
        rewritten = [item for item in self.report(destination)["passes"]
                     if item["name"] == "listget" and item["function"] == before["symbol"]]
        self.assertEqual(len(rewritten), 1)
        event = rewritten[0]
        self.assertTrue(event["changed"])
        self.assertEqual(event["reported_rewrites"], 1)
        self.assertEqual(sum(event["before_operations"].values()),
                         sum(event["after_operations"].values()))
        diff = (destination / event["diff"]).read_text(encoding="utf-8")
        self.assertIn("list.get", diff)
        self.assertIn("list.load", diff)

    def test_disabling_all_passes_still_captures_verified_typed_ir(self):
        program = self.source(LOOP)
        env = dict(self.env, PYSTACHY_OPT="-all")
        completed, destination = self.inspect(program, args=("--function", "total"), env=env)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        before = self.named_function(self.snapshot(destination, "typed-before"), "total")
        after = self.named_function(self.snapshot(destination, "typed-after"), "total")
        self.assertTrue(any(op["op"] == "rt" and op["text"] == "list.get"
                            for op in self.operations(after)))
        # The depth policy is no optimization: it still runs, and drops only the entry-depth
        # snapshot of this function, which neither recurses nor has a handler.
        before_ops = [op for op in self.operations(before) if op["text"] != "recursion.depth"]
        self.assertEqual(before_ops, self.operations(after))
        self.assertEqual([event["name"] for event in self.report(destination)["program_passes"]], ["recursionscope"])
        passes = self.report(destination)["passes"]
        self.assertFalse(any(event["name"] in {"charslots", "listget", "listguard", "dictfuse", "unionslots", "nullcheck"}
                             for event in passes), "disabled pass was reported as executed")
        ordinary = self.ordinary_ir(program, env=env)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)

    def test_recursion_policy_pass_reports_counted_functions_by_symbol(self):
        program = self.source('''
def leaf(n: int) -> int:
    return n + 1
def recursive(n: int) -> int:
    if n <= 0:
        return 0
    return recursive(n - 1) + leaf(n)
def kernel(n: int) -> int:
    total = 0
    for i in range(n):
        total += leaf(i) + recursive(i)
    return total
print(kernel(3))
''')
        ordinary = self.ordinary_ir(program)
        completed, destination = self.inspect(program, args=("--function", "kernel"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)
        report = self.report(destination)
        events = {event["name"]: event for event in report["program_passes"]}
        self.assertEqual(set(events), {"recursionscope"})
        event = events["recursionscope"]
        self.assertEqual(event["return_unit"], "counted source functions")
        self.assertEqual(event["reported_transformations"], 1)
        self.assertEqual(event["added_functions"], [])
        self.assertEqual(event["removed_functions"], [])
        self.assertFalse(event["order_changed"])
        self.assertIn("@f.recursive", event["changed_functions"])
        self.assertIn("@f.kernel", event["changed_functions"])
        snapshots = json.loads((destination / event["snapshot"]).read_text())
        before, after = snapshots["before"], snapshots["after"]
        for snapshot in (before, after):
            totals = snapshot["totals"]
            self.assertEqual(totals["slots"], sum(fn["slots"] for fn in snapshot["functions"].values()))
            self.assertEqual(totals["operation_count"], sum(totals["operations"].values()))
            self.assertEqual(set(totals["guards"]), {"enter", "resume", "leave", "depth", "restore"})
        for name in ("@f.leaf", "@f.recursive", "@f.kernel"):
            self.assertTrue(before["functions"][name]["recursion"]["counted"], name)
            self.assertEqual(before["functions"][name]["guards"]["depth"], 1, name)
        self.assertTrue(after["functions"]["@f.recursive"]["recursion"]["counted"])
        self.assertEqual(after["functions"]["@f.recursive"]["guards"]["enter"], 1)
        # (it calls only itself and leaf: closed recursion, whose depth lowering passes along)
        self.assertTrue(after["functions"]["@f.recursive"]["recursion"]["closed"])
        self.assertFalse(before["functions"]["@f.recursive"]["recursion"]["closed"])
        self.assertEqual(after["functions"]["@f.recursive"]["guards"]["restore"], 0)
        for name in ("@f.leaf", "@f.kernel"):
            self.assertFalse(after["functions"][name]["recursion"]["counted"], name)
            self.assertEqual(sum(after["functions"][name]["guards"].values()), 0, name)
        self.assertIn("@f.kernel", before["selected_snapshots"])
        self.assertNotIn("@f.leaf", before["selected_snapshots"])
        self.assertTrue((destination / event["diff"]).is_file())

    def test_zero_program_result_does_not_invent_refusal(self):
        program = self.source("stream = open('never-opened-for-observation')\nstream.close()\n")
        completed, destination = self.inspect(program, args=("--function", "no_such_function"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = self.report(destination)
        self.assertEqual(len(report["program_passes"]), 1)
        for event in report["program_passes"]:
            self.assertEqual(event["reported_transformations"], 0)
            self.assertEqual(event["before_selected_totals"]["functions"], 0)
            self.assertGreater(event["before_totals"]["functions"], 0)
            self.assertNotIn("refusal_reason", event)
            self.assertIn("zero does not identify", event["explanation_scope"])
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)

    def test_recursive_requests_share_identity_only_for_matching_layouts(self):
        program = ROOT / "tests/programs/generics/generic_distinct_layouts.py"
        completed, destination = self.inspect(program, args=("--function", "no_such_function"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = self.report(destination)
        selected = report["attempts"][-1]["class_specializations"]
        layouts = {cls["fields"]["values"]: (identity, cls) for identity, cls in selected.items()
                   if cls["template"] == "Collection"}
        self.assertEqual(set(layouts), {"list[int]", "tuple[int,int]"})
        identity, native_list = layouts["list[int]"]
        self.assertEqual(native_list["fields"]["next"], identity)
        self.assertEqual(native_list["bindings"], {"T": "int"})
        self.assertEqual(layouts["tuple[int,int]"][1]["bindings"], native_list["bindings"])
        self.assertCountEqual(native_list["request_keys"],
                              ["Collection(list[int])", "Collection[);T=int", "Collection<list[int]>;T=int"])
        self.assertEqual(set(report["pass_contracts"]), {"charslots", "listget", "listguard", "dictfuse", "unionslots", "nullcheck"})
        self.assertIn("read-effect-bounds", report["pass_contracts"]["unionslots"]["invalidates"])

    def test_rejected_class_is_explained_without_publishing_its_tentative_key(self):
        program = self.source("class Kept:\n    def __init__(self, value):\n        self.value = value\n"
                              "class Broken:\n    def __init__(self, value):\n        self.value = missing\n"
                              "x = Kept('yes')\ny = Broken(1)\n")
        ordinary = self.ordinary_ir(program)
        completed, destination = self.inspect(program, args=("--allocation-reasons",))
        self.assertEqual((ordinary.returncode, completed.returncode), (1, 1))
        self.assertEqual((destination / "compiler.stderr").read_bytes(), ordinary.stderr)
        report = self.report(destination)
        self.assertIn("specializing Broken(int)", report["diagnostics"][0]["context"][-1])
        attempt = report["attempts"][-1]
        self.assertEqual(attempt["status"], "failed")
        self.assertEqual([cls["template"] for cls in attempt["class_specializations"].values()], ["Kept"])
        self.assertEqual((attempt["allocations"]["status"], attempt["allocations"]["sites"]), ("unavailable", []))

    def test_semantic_rejection_links_imported_specialization_without_parsing_paths(self):
        support = self.source("def add(value):\n    return value + 'x'\n", "folder:é/worker_support.py")
        program = self.source("import worker_support\nprint(worker_support.add(1))\n", "folder:é/program.py")
        syntax_only = subprocess.run(
            [sys.executable, str(ROOT / "pystachy.py"), "check", str(program)],
            cwd=ROOT, env=self.env, capture_output=True, timeout=40,
        )
        self.assertEqual(syntax_only.returncode, 0, syntax_only.stderr)
        completed, destination = self.inspect(program)
        self.assertEqual(completed.returncode, 1, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["status"], "rejected")
        self.assertFalse(report["verification"]["completed"])
        self.assertEqual(len(report["diagnostics"]), 1)
        diagnostic = report["diagnostics"][0]
        self.assertEqual(diagnostic["code"], "PYS0001")
        self.assertEqual(diagnostic["phase"], "semantic")
        self.assertEqual(diagnostic["file"], str(support))
        self.assertEqual(diagnostic["line"], 2)
        self.assertIsNone(diagnostic["column"])
        self.assertIn("unsupported operand", diagnostic["message"])
        self.assertTrue(any("add(int)" in context for context in diagnostic["context"]))
        self.assertFalse((destination / "llvm.ll").exists())
        self.assertTrue(all(stage["status"] == "unavailable" for stage in report["stages"]))
        pipeline = report["attempts"][-1]["pipeline"]
        self.assertEqual(pipeline["active_stage"], "discover")
        self.assertEqual(pipeline["completed_stages"], ["prepare"])
        self.assertEqual(pipeline["status"], "partial")
        self.assertTrue(all(stage["status"] != "completed" for stage in pipeline["stages"]))

    def test_syntax_failure_is_not_reported_as_semantic_or_verified(self):
        program = self.source("def broken(:\n    pass\n")
        completed, destination = self.inspect(program)
        self.assertEqual(completed.returncode, 1, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["status"], "rejected")
        self.assertFalse(report["verification"]["completed"])
        self.assertEqual(report["diagnostics"][0]["phase"], "parse")
        self.assertEqual(report["diagnostics"][0]["file"], str(program))
        self.assertEqual(report["diagnostics"][0]["line"], 1)
        self.assertFalse((destination / "llvm.ll").exists())

    def test_function_filter_does_not_suppress_other_compile_errors(self):
        program = self.source(LOOP + "\ndef unrelated(value: int) -> int:\n    return value + 'x'\n")
        completed, destination = self.inspect(program, args=("--function", "total"))
        self.assertEqual(completed.returncode, 1, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["status"], "rejected")
        self.assertIn("unsupported operand", report["diagnostics"][0]["message"])
        self.assertFalse((destination / "llvm.ll").exists())

    def test_retries_are_observed_without_transient_diagnostics_or_duplicate_functions(self):
        # Box.payload, typed int by __init__, is given a float by a method template: a field join
        # that the program is compiled again for (a template's field or a local is joined in place)
        program = self.source("class Box:\n"
                              "    def __init__(self, payload: int) -> None:\n        self.payload = payload\n"
                              "    def put(self, value):\n        self.payload = value\n"
                              "def pick(flag: bool) -> Box:\n"
                              "    box = Box(300)\n    if flag:\n        box.put(2.5)\n"
                              "    return box\nprint(pick(True).payload)\n")
        completed, destination = self.inspect(program, args=("--function", "pick"))
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["diagnostics"], [])
        self.assertGreaterEqual(len(report["attempts"]), 2, "the fixture is no longer compiled again")
        self.assertGreater(report["attempts"][0]["new_type_hints"], 0)
        self.assertTrue(any(attempt["status"] == "retry" for attempt in report["attempts"]))
        self.assertEqual(report["attempts"][-1]["status"], "completed")
        self.assertEqual(report["attempts"][-1]["pipeline"]["completed_stages"], PIPELINE_STAGES)
        for attempt in report["attempts"][:-1]:
            pipeline = attempt["pipeline"]
            self.assertEqual(pipeline["status"], "partial")
            self.assertNotIn("lower", pipeline["completed_stages"])
            self.assertTrue(all(stage["status"] != "completed" for stage in pipeline["stages"]))
        self.named_function(self.snapshot(destination, "typed-before"), "pick")
        self.named_function(self.snapshot(destination, "typed-after"), "pick")
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)

    def test_dynamic_types_match_the_emitted_descriptors(self):
        program = self.source("# pystachy: dynamic-any\nfrom typing import Any\n"
                              "class Base:\n    pass\nclass Sub(Base):\n    pass\n"
                              "def name(x: Any) -> str:\n    return type(x).__name__\n"
                              "def call(f: Any) -> Any:\n    return f()\n"
                              "print(name(Base()), name(Sub()), call(lambda: 1))\n")
        completed, destination = self.inspect(program)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        types = {entry["symbol"]: entry for entry in self.snapshot(destination, "typed-after")["dynamic_types"]}
        self.assertEqual(types["@dt.Sub"]["base"], "@dt.Base")
        self.assertEqual((types["@dt.Base"]["payload"], types["@dt.Sub"]["payload"]), ("Base", "Sub"))
        self.assertNotEqual(types["@dt.Base"]["cls"], types["@dt.Sub"]["cls"])
        self.assertTrue(any(entry["kind"] == 9 and entry["payload"].startswith("fn[") for entry in types.values()))
        # Each entry's kind, class number, base and flags are those of the descriptor in the LLVM.
        emitted = {}
        for line in (destination / "llvm.ll").read_text().splitlines():
            found = re.match(r"(@dtf?\.\S+) = internal constant .*?\{i64 (-?\d+), ptr [^,]+, ptr [^,]+, "
                             r"i64 (-?\d+), ptr ([^,]+), i64 (-?\d+),", line)
            if found:
                symbol, kind, cls, base, flags = found.groups()
                emitted[symbol] = (int(kind), int(cls), "" if base == "null" else base, int(flags))
        self.assertEqual(emitted, {symbol: (entry["kind"], entry["cls"], entry["base"], entry["flags"])
                                   for symbol, entry in types.items()})

    def test_repaired_import_uses_current_bytes_and_no_prior_failure_state(self):
        support = self.source("def add(value):\n    return value + 'x'\n", "worker_support.py")
        program = self.source("import worker_support\nprint(worker_support.add(1))\n")
        failed, failure_dir = self.inspect(program, output="failed")
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertEqual(self.report(failure_dir)["status"], "rejected")
        support.write_text("def add(value):\n    return value + 2\n", encoding="utf-8")
        completed, destination = self.inspect(program, output="repaired")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["diagnostics"], [])
        self.assertEqual(report["status"], "ok")
        modules = {item["path"]: item["sha256"] for item in report["input"]["modules"]}
        self.assertEqual(modules[str(support)], hashlib.sha256(support.read_bytes()).hexdigest())
        ordinary = self.ordinary_ir(program)
        self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
        self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)

    def test_timeout_is_distinct_from_rejection_and_has_no_success_artifact(self):
        program = self.source(LOOP)
        completed, destination = self.inspect(program, args=("--timeout", "0.000001"))
        self.assertEqual(completed.returncode, 124, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["status"], "timeout")
        self.assertFalse(report["verification"]["completed"])
        self.assertFalse((destination / "llvm.ll").exists())

    def test_invalid_timeout_fails_before_creating_artifacts(self):
        program = self.source(LOOP)
        for index, invalid in enumerate(("0", "-1", "nan", "inf")):
            with self.subTest(timeout=invalid):
                completed, destination = self.inspect(program, output=f"invalid-{index}",
                                                      args=("--timeout", invalid))
                self.assertEqual(completed.returncode, 2, completed.stderr)
                self.assertFalse(destination.exists())

    def test_missing_input_is_setup_failure_not_program_rejection(self):
        program = self.directory / "missing.py"
        completed, destination = self.inspect(program)
        self.assertEqual(completed.returncode, 2, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["status"], "error")
        self.assertEqual(report["attempts"], [])
        self.assertEqual(report["diagnostics"][0]["phase"], "input")
        self.assertFalse(report["verification"]["completed"])
        self.assertFalse((destination / "llvm.ll").exists())

    @unittest.skipUnless(hasattr(os, "mkfifo") and hasattr(os, "killpg"), "requires POSIX FIFOs")
    def test_fifo_input_cannot_block_error_or_timeout_reporting(self):
        source = self.directory / "source.py"
        os.mkfifo(source)
        # Keep temporary staging owned by this test even when the negative
        # control is killed before TemporaryDirectory can clean itself up.
        env = dict(self.env, TMPDIR=str(self.directory))
        for name, timeout, expected_code, expected_status in (
            ("nonregular", "5", 2, "error"),
            ("expired", "0.000001", 124, "timeout"),
        ):
            with self.subTest(status=expected_status):
                destination = self.directory / name
                process = subprocess.Popen(
                    [sys.executable, str(TOOL), str(source), "--output", str(destination),
                     "--timeout", timeout], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, text=True, start_new_session=True,
                )
                try:
                    _, stderr = process.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.communicate(timeout=5)
                    self.fail("FIFO blocked the CLI beyond its worker deadline")
                finally:
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.communicate(timeout=5)
                self.assertEqual(process.returncode, expected_code, stderr)
                report = self.report(destination)
                self.assertEqual(report["status"], expected_status)
                self.assertIsNone(report["input"]["sha256"])
                self.assertFalse(report["verification"]["completed"])
                self.assertTrue(all(stage["status"] == "unavailable" for stage in report["stages"]))
                self.assertFalse((destination / "llvm.ll").exists())
                if expected_status == "error":
                    self.assertEqual(report["diagnostics"][0]["code"], "PYS9001")
                    self.assertEqual(report["diagnostics"][0]["phase"], "input")
                    self.assertIn("regular file", report["diagnostics"][0]["message"])
                    self.assertEqual(report["attempts"], [])
        regular = self.source(LOOP, "regular.py")
        linked = self.directory / "linked.py"
        linked.symlink_to(regular)
        completed, destination = self.inspect(linked, output="linked-report")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(self.report(destination)["input"]["sha256"],
                         hashlib.sha256(regular.read_bytes()).hexdigest())

    def test_output_and_missing_parent_do_not_create_imports_during_observation(self):
        # Creating the destination before compiling turns an absent module into
        # a namespace package and flips the program's optional-import branch.
        for output in ("inspection_out", "inspection_out/nested/report"):
            with self.subTest(output=output), tempfile.TemporaryDirectory() as temporary:
                source = Path(temporary) / "program.py"
                source.write_text("try:\n    import inspection_out\n    print('present')\n"
                                  "except ImportError:\n    print('missing')\n", encoding="utf-8")
                ordinary = self.ordinary_ir(source)
                self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
                self.assertIn(b"missing", ordinary.stdout)
                destination = Path(temporary) / output
                completed = subprocess.run(
                    [sys.executable, str(TOOL), str(source), "--output", str(destination)],
                    cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=40,
                )
                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertEqual((destination / "llvm.ll").read_bytes(), ordinary.stdout)

    def test_changed_import_cannot_certify_bytes_that_were_not_compiled(self):
        support = self.source("value = 111\n", "worker_support.py")
        program = self.source("import worker_support\nprint(worker_support.value)\n")
        destination = self.directory / "changed"
        destination.mkdir()
        script = '''
import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd() / "tools"))
import inspect_compiler
from src.pystachy_compiler.gen import Gen
source, output, dependency = sys.argv[1:]
original_program = Gen.program
def change_loaded_input(gen, modules):
    Path(dependency).write_text("value = 222\\n", encoding="utf-8")
    return original_program(gen, modules)
Gen.program = change_loaded_input
raise SystemExit(inspect_compiler.worker(argparse.Namespace(
    source=source, output=output, function="", allocation_reasons=True)))
'''
        completed = subprocess.run(
            [sys.executable, "-c", script, str(program), str(destination), str(support)],
            cwd=ROOT, env=self.env, capture_output=True, text=True, timeout=40,
        )
        self.assertEqual(completed.returncode, 2, completed.stderr)
        report = self.report(destination)
        self.assertEqual(report["status"], "error")
        self.assertTrue(report["input"]["changed_during_compilation"])
        self.assertFalse(report["verification"]["completed"])
        self.assertTrue(any(diagnostic["code"] == "PYS9003" for diagnostic in report["diagnostics"]))
        reads = [item for item in report["input"]["modules"] if item["path"] == str(support)]
        self.assertTrue(reads)
        expected = hashlib.sha256(b"value = 111\n").hexdigest()
        self.assertTrue(any(item["source_sha256"] == expected for item in reads))
        self.assertTrue(any(item["changed_since_read"] for item in reads))
        self.assertTrue(all(stage["status"] != "completed" for stage in report["stages"]))
        for attempt in report["attempts"]:
            pipeline = attempt["pipeline"]
            self.assertEqual((pipeline["source_provenance"], pipeline["status"]), ("inconsistent", "partial"))
            self.assertTrue(all(stage["status"] != "completed" for stage in pipeline["stages"]))
            boundary = attempt["dynamic_boundary"]
            self.assertEqual(boundary["source_provenance"], "inconsistent")
            self.assertTrue(all(footprint["status"] != "completed" for footprint in boundary["footprints"].values()))
            self.assertEqual(attempt["allocations"]["source_provenance"], "inconsistent")
            self.assertNotEqual(attempt["allocations"]["status"], "completed")

    def test_crlf_source_hashes_distinguish_raw_bytes_from_consumed_text(self):
        program = self.source(LOOP)
        raw = LOOP.replace("\n", "\r\n").encode("utf-8")
        program.write_bytes(raw)
        completed, destination = self.inspect(program)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = self.report(destination)
        self.assertFalse(report["input"]["changed_during_compilation"])
        reads = [item for item in report["input"]["modules"] if item["path"] == str(program)]
        self.assertTrue(reads)
        for item in reads:
            self.assertEqual(item["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(item["source_sha256"], hashlib.sha256(LOOP.encode("utf-8")).hexdigest())
            self.assertFalse(item["changed_since_read"])

    def test_existing_output_is_preserved_including_stale_success_artifacts(self):
        program = self.source("missing_name\n")
        destination = self.directory / "report"
        destination.mkdir()
        old_report = b'{"status": "old-success"}\n'
        (destination / "report.json").write_bytes(old_report)
        old_ir = b"previous LLVM, must not masquerade as this run\n"
        (destination / "llvm.ll").write_bytes(old_ir)
        completed, _ = self.inspect(program)
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual((destination / "report.json").read_bytes(), old_report)
        self.assertEqual((destination / "llvm.ll").read_bytes(), old_ir)
        self.assertEqual(program.read_text(encoding="utf-8"), "missing_name\n")

    def test_output_cannot_replace_source_file(self):
        program = self.source(LOOP)
        original = program.read_bytes()
        completed, _ = self.inspect(program, output=program.name)
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(program.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
