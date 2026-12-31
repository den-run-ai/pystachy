"""PYSTACHY_IRCHECK's modes: the verifier runs by default, and what it finds is then an error.

Unset or empty, the compiler verifies the typed IR it builds and a finding ends the compilation
once it has its result, as an error for each function that says the check is the compiler's own.
`warn` verifies the same IR at the same stages, and a finding changes nothing but stderr: the
compilation succeeds with the LLVM IR it has unverified (`0`), warns once for each function, and
counts as one that warned, which the driver does not cache. `1` makes a finding an internal error
where it is made. By default, and with `warn`, a function is verified after analysis and, where a
later stage changed it, once more as that leaves it; `1` verifies after each stage that changed
it. A finding of an attempt that the driver discards (a trial's) is one too, as one of an attempt
whose result was discarded; with `1` it ends the compilation, where it was compiled around.
runtime.py is verified only where the setting is `1`.

Each case compiles in a fresh CPython-hosted interpreter, where a wrapper of the verifier's entry
points reports a finding in the functions a case names: the verifier accepts all the IR that the
compiler builds for these programs.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
REPORT = (" Please report it at "
          "https://github.com/den-run-ai/pystachy/issues. PYSTACHY_IRCHECK=1 makes this an error, "
          "PYSTACHY_IRCHECK=0 turns the check off.")
ADVICE = "; the compiled program may misbehave." + REPORT
# (the default's first line, after the finding: the result's IR, or only a discarded attempt's)
OWN = (". This is the compiler's own check of the code it generated, not an error in your program: please "
       "report it at https://github.com/den-run-ai/pystachy/issues. To keep working, set PYSTACHY_IRCHECK=warn, "
       "which compiles the program anyway")
FATAL = OWN + ", though the compiled program may misbehave; PYSTACHY_IRCHECK=0 turns the check off."
FATAL_DISCARDED = OWN + "; PYSTACHY_IRCHECK=0 turns the check off."
WORKER = r'''
import hashlib
import json
import sys
sys.path.insert(0, sys.argv[1])
from src.pystachy_compiler import diagnostics, driver, optimizations
from src.pystachy_compiler.gen import Gen
from src.pystachy_compiler.ir_module import IRModule

path, spec = sys.argv[2], json.loads(sys.argv[3])
targets = spec.get("functions", [])
calls = {name: 0 for name in targets}
# (each watched function's verifications, by the stage that ran them: PipelineState.active)
seen = {name: [] for name in spec.get("watch", [])}
state = {"failed_trial": False, "found_in_trial": False, "verified": 0}


def active():
    return spec.get("when", "always") == "always" or diagnostics.TRIAL


def inject(owner, fn, what):
    if fn.f.ll in calls and active():
        calls[fn.f.ll] += 1
        if spec.get("how") == "exception":
            raise KeyError("injected")
        owner.bad_ir(fn, fn.blocks[0], what)


verify, pass_check, verify_machine, program = Gen.verify, optimizations.gen_pass_check, IRModule.verify_machine, Gen.program


def checked_verify(gen, fn, eh):
    state["verified"] += 1
    stage = gen.pipeline.active
    if fn.f.ll in seen:
        seen[fn.f.ll].append(stage)
    # (at: the verifications that find the fault. "optimize": those of the passes' own results
    # alone; "after-analysis": every one after the first, of a fault that a later stage leaves)
    at = spec.get("at", "")
    if spec.get("site") == "verify" and (at == "" or (at == "optimize" and stage == "optimize")
                                         or (at == "after-analysis" and stage != "analyze")):
        inject(gen, fn, "injected finding")
    return verify(gen, fn, eh)


def checked_pass(gen, fn, contract, after):
    if spec.get("site") == "pass" and fn.f.ll in calls and active():
        calls[fn.f.ll] += 1
        diagnostics.fail(f"internal error: {contract.name} requires an injected contract in {fn.f.ll}", 0)
    return pass_check(gen, fn, contract, after)


def checked_machine(module, fn):
    if spec.get("site") == "machine":
        inject(module, fn, "injected machine finding")
    return verify_machine(module, fn)


def attempt(gen, mods):
    trial = diagnostics.TRIAL
    result = program(gen, mods)
    if trial and spec.get("then") == "fail-trial" and not state["failed_trial"]:
        # (the trial's IR is built and verified: now the trial fails, and the driver discards it)
        state["failed_trial"] = True
        state["found_in_trial"] = len(diagnostics.CHECKFAILS) > 0
        raise KeyError("the trial fails")
    return result


Gen.verify, optimizations.gen_pass_check, IRModule.verify_machine, Gen.program = checked_verify, checked_pass, checked_machine, attempt
diagnostics.SRC = path
source = open(path, encoding=diagnostics.RAW).read()
if spec.get("runtime"):
    ir = driver.runtime_ir(path, source, False)
else:
    ir = driver.compile_program(path, source, driver.program_dirs(path, sys.argv[1]), "")
print(json.dumps({"ir": hashlib.sha256(ir.encode(diagnostics.RAW)).hexdigest(), "warned": diagnostics.WARNED[0],
                  "calls": calls, "seen": seen, "left": len(diagnostics.CHECKFAILS) + len(diagnostics.CHECKPAST),
                  "checking": diagnostics.CHECKING[0], **state}))
'''
# tally: two passes change it; guarded: no pass does, and eh_ir rewrites it; plain: neither
STAGES = """\
def tally(xs: list[int], seen: dict[int, int]) -> int:
    n = 0
    for i in range(len(xs)):
        if xs[i] in seen:
            seen[xs[i]] += 1
        else:
            seen[xs[i]] = 1
        n += xs[i]
    return n


def guarded(xs: list[int], k: int) -> int:
    n = 0
    try:
        for i in range(len(xs)):
            n += xs[i]
        return n + xs[k]
    except IndexError:
        return -1


def plain(x: int) -> int:
    return x + 1


print(tally([1, 2, 2], {}), guarded([1, 2], 5), plain(1))
"""
SEVEN = "".join(f"def f{n}(x: int) -> int:\n    return x + {n}\n\n\n" for n in range(7)) \
    + "print(" + ", ".join(f"f{n}(1)" for n in range(7)) + ")\n"


class Compiled:
    def __init__(self, result):
        self.status = result.returncode
        self.stderr = result.stderr
        self.record = json.loads(result.stdout) if result.returncode == 0 else {}
        self.ir = self.record.get("ir", "")


class IRCheckModes(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
        self.env.update(PYSTACHY_HOME=str(ROOT))

    def source(self, text):
        path = self.directory / "probe.py"
        path.write_text(text, encoding="utf-8")
        return path

    def compile(self, path, mode, **spec):
        # mode: PYSTACHY_IRCHECK's value, or None where it is unset
        env = dict(self.env) if mode is None else dict(self.env, PYSTACHY_IRCHECK=mode)
        result = subprocess.run([sys.executable, "-c", WORKER, str(ROOT), str(path), json.dumps(spec)],
                                cwd=ROOT, env=env, text=True, capture_output=True, timeout=300)
        return Compiled(result)

    def test_warn_warns_and_emits_the_unchecked_ir(self):
        path = self.source(SEVEN)
        for site, what in (("verify", "block entry: injected finding"),
                           ("pass", "charslots requires an injected contract in @f.f3"),
                           ("machine", "block entry: injected machine finding")):
            with self.subTest(site=site):
                off = self.compile(path, "0", site=site, functions=["@f.f3"])
                self.assertEqual((off.status, off.stderr, off.record["warned"]), (0, "", False))
                self.assertEqual(off.record["calls"], {"@f.f3": 0}, "PYSTACHY_IRCHECK=0 verified a function")
                self.assertEqual(off.record["verified"], 0)
                warned = self.compile(path, "warn", site=site, functions=["@f.f3"])
                self.assertEqual(warned.status, 0, warned.stderr)
                self.assertEqual(warned.stderr, f"pystachy: warning: internal check failed in @f.f3 ({what}){ADVICE}\n")
                # (the same LLVM IR as unverified, and a compilation the driver does not cache)
                self.assertEqual(warned.ir, off.ir)
                self.assertTrue(warned.record["warned"])
                # (a function with a finding is not verified again, by a later stage or pass)
                self.assertEqual(warned.record["calls"], {"@f.f3": 1})
                self.assertEqual((warned.record["left"], warned.record["checking"]), (0, False))
                error = self.compile(path, "1", site=site, functions=["@f.f3"])
                self.assertEqual(error.status, 1)
                expected = (f"internal error: bad IR in @f.f3, {what}" if site != "pass" else f"internal error: {what}")
                self.assertEqual(error.stderr, f"{path}:0: error: {expected}\n")

    def test_default_ends_the_compilation_with_the_compiler_s_own_error(self):
        # (once the compilation has its result, as warn reports it: the error names the function
        # and says that the check is the compiler's own, asks for a report and names warn)
        path = self.source(SEVEN)
        for site, what in (("verify", "block entry: injected finding"),
                           ("pass", "charslots requires an injected contract in @f.f3"),
                           ("machine", "block entry: injected machine finding")):
            for mode in (None, ""):
                with self.subTest(site=site, mode=mode):
                    default = self.compile(path, mode, site=site, functions=["@f.f3"])
                    self.assertEqual(default.status, 1)
                    self.assertEqual(default.stderr, f"pystachy: error: internal check failed in @f.f3 ({what}){FATAL}\n")
                    self.assertEqual(default.record, {})

    def test_by_default_a_changed_function_is_verified_once_more_as_it_ends(self):
        path = self.source(STAGES)
        names = ["@f.tally", "@f.guarded", "@f.plain"]
        off = self.compile(path, "0", watch=names)
        default = self.compile(path, None, watch=names)
        warned = self.compile(path, "warn", watch=names)
        checked = self.compile(path, "1", watch=names)
        for compiled in (off, default, warned, checked):
            self.assertEqual((compiled.status, compiled.stderr, compiled.ir), (0, "", off.ir))
        # (after analysis, and once as finalizing leaves it where a pass or eh_ir changed it;
        # with 1 after each pass that changed it, so that a finding names the pass. warn
        # verifies what the default does, so that neither costs more than the other)
        self.assertEqual(default.record["seen"], {"@f.tally": ["analyze", "finalize"],
                                                  "@f.guarded": ["analyze", "finalize"], "@f.plain": ["analyze"]})
        self.assertEqual((warned.record["seen"], warned.record["verified"]), (default.record["seen"], default.record["verified"]))
        self.assertEqual(checked.record["seen"], {"@f.tally": ["analyze", "optimize", "optimize"],
                                                  "@f.guarded": ["analyze", "finalize"], "@f.plain": ["analyze"]})
        self.assertEqual(off.record["seen"], {name: [] for name in names})
        # A fault that a stage after analysis leaves in the IR: the last verification finds it, in
        # the IR that is lowered (an error by default, a warning with warn); with 1 it is an error
        # where the stage made it.
        for name in ("@f.tally", "@f.guarded"):
            with self.subTest(left_by_a_later_stage=name):
                warned = self.compile(path, "warn", site="verify", at="after-analysis", functions=[name])
                self.assertEqual(warned.status, 0, warned.stderr)
                self.assertEqual(warned.stderr, "pystachy: warning: internal check failed in "
                                 f"{name} (block entry: injected finding){ADVICE}\n")
                self.assertEqual((warned.ir, warned.record["warned"], warned.record["calls"]), (off.ir, True, {name: 1}))
                default = self.compile(path, None, site="verify", at="after-analysis", functions=[name])
                self.assertEqual((default.status, default.stderr),
                                 (1, f"pystachy: error: internal check failed in {name} (block entry: injected finding){FATAL}\n"))
                error = self.compile(path, "1", site="verify", at="after-analysis", functions=[name])
                self.assertEqual(error.status, 1)
                self.assertEqual(error.stderr, f"{path}:0: error: internal error: bad IR in {name}, block entry: injected finding\n")
        # What the default and warn do not see: a fault that only the result of one pass shows and
        # a later pass or stage removes again (here tally's IR between its passes). The IR that is
        # lowered verifies, so they say nothing; 1 reports it after the pass that made it.
        for mode in (None, "warn"):
            default = self.compile(path, mode, site="verify", at="optimize", functions=["@f.tally"])
            self.assertEqual((default.status, default.stderr, default.ir), (0, "", off.ir))
            self.assertEqual((default.record["warned"], default.record["calls"]), (False, {"@f.tally": 0}))
        error = self.compile(path, "1", site="verify", at="optimize", functions=["@f.tally"])
        self.assertEqual(error.status, 1)
        self.assertEqual(error.stderr, f"{path}:0: error: internal error: bad IR in @f.tally, block entry: injected finding\n")

    def test_no_finding_is_silent_and_cacheable_in_every_mode(self):
        path = self.source(SEVEN)
        results = [self.compile(path, mode) for mode in ("0", None, "", "warn", "1")]
        for compiled in results:
            self.assertEqual((compiled.status, compiled.stderr, compiled.record["warned"]), (0, "", False))
            self.assertEqual(compiled.ir, results[0].ir)
        self.assertEqual(results[0].record["verified"], 0)
        for compiled in results[1:]:
            self.assertGreater(compiled.record["verified"], 7)
        # (an explicit value that is none of 0, 1 and warn turns the check off, as it always did)
        other = self.compile(path, "off", site="verify", functions=["@f.f3"])
        self.assertEqual((other.status, other.stderr, other.record["verified"], other.ir), (0, "", 0, results[0].ir))

    def test_each_function_warns_once_and_the_rest_are_counted(self):
        path = self.source(SEVEN)
        names = [f"@f.f{n}" for n in range(7)]
        off = self.compile(path, "0", site="verify", functions=names)
        for count, tail in ((2, []), (5, []), (6, ["pystachy: warning: internal check failed in 1 more function"]),
                            (7, ["pystachy: warning: internal check failed in 2 more functions"])):
            with self.subTest(functions=count):
                warned = self.compile(path, "warn", site="verify", functions=names[:count])
                self.assertEqual(warned.status, 0, warned.stderr)
                lines = [f"pystachy: warning: internal check failed in {name} (block entry: injected finding)"
                         for name in names[:min(count, 5)]]
                lines[0] += ADVICE
                self.assertEqual(warned.stderr.splitlines(), lines + tail)
                self.assertEqual(warned.ir, off.ir)
                self.assertEqual(warned.record["calls"], {name: 1 for name in names[:count]})
                # (by default the same lines are errors, the first saying whose check it is)
                default = self.compile(path, None, site="verify", functions=names[:count])
                errors = [line.replace("pystachy: warning: ", "pystachy: error: ") for line in lines + tail]
                errors[0] = errors[0][:-len(ADVICE)] + FATAL
                self.assertEqual((default.status, default.stderr.splitlines()), (1, errors))

    def test_a_verifier_exception_is_a_finding(self):
        path = self.source(SEVEN)
        off = self.compile(path, "0", site="verify", functions=["@f.f3"], how="exception")
        for site in ("verify", "machine"):
            with self.subTest(site=site):
                warned = self.compile(path, "warn", site=site, functions=["@f.f3"], how="exception")
                self.assertEqual(warned.status, 0, warned.stderr)
                self.assertEqual(warned.stderr, "pystachy: warning: internal check failed in @f.f3 "
                                 f"(the verifier raised KeyError: 'injected'){ADVICE}\n")
                self.assertEqual((warned.ir, warned.record["warned"]), (off.ir, True))
                default = self.compile(path, None, site=site, functions=["@f.f3"], how="exception")
                self.assertEqual((default.status, default.stderr), (1, "pystachy: error: internal check failed in @f.f3 "
                                 f"(the verifier raised KeyError: 'injected'){FATAL}\n"))
                error = self.compile(path, "1", site=site, functions=["@f.f3"], how="exception")
                self.assertNotEqual(error.status, 0)
                self.assertIn("KeyError: 'injected'", error.stderr)

    def test_a_discarded_trial_s_finding_is_reported_as_one(self):
        # (optional_subclass_call.py's one attempt is a trial, which keeps optional imports' except
        # clauses: driver.compile_program. Here it fails once its IR is built and verified, so the
        # driver compiles the program again without it)
        program = ROOT / "tests/programs/optional/optional_subclass_call.py"
        off = self.compile(program, "0", then="fail-trial")
        self.assertEqual((off.status, off.stderr, off.record["failed_trial"]), (0, "", True))
        warned = self.compile(program, "warn", site="verify", functions=["@f.need"], when="trial", then="fail-trial")
        self.assertEqual(warned.status, 0, warned.stderr)
        self.assertTrue(warned.record["found_in_trial"], "the trial's verification found nothing")
        self.assertEqual(warned.record["calls"], {"@f.need": 1})
        # (the compiler built bad IR for this program, though none of the result: the warning says
        # so, and not that the compiled program may misbehave; the program compiles as it does
        # unverified, and the driver does not cache it)
        self.assertEqual(warned.stderr, "pystachy: warning: internal check failed in @f.need (block entry: "
                         f"injected finding, in an attempt whose result was discarded).{REPORT}\n")
        self.assertEqual((warned.record["warned"], warned.ir, warned.record["left"]), (True, off.ir, 0))
        # (by default it is an error, which says so too)
        default = self.compile(program, None, site="verify", functions=["@f.need"], when="trial", then="fail-trial")
        self.assertEqual((default.status, default.stderr), (1, "pystachy: error: internal check failed in @f.need (block entry: "
                         f"injected finding, in an attempt whose result was discarded){FATAL_DISCARDED}\n"))
        # (no finding in a trial that fails: nothing to report)
        for mode in (None, "warn"):
            clean = self.compile(program, mode, then="fail-trial")
            self.assertEqual((clean.status, clean.stderr, clean.record["warned"], clean.ir), (0, "", False, off.ir))

    def test_an_error_setting_reports_a_trial_s_finding(self):
        # With PYSTACHY_IRCHECK=1 a finding inside a trial ends the compilation (#2107,
        # diagnostics.STRICT_TRIALS): it was the trial's failure, so the program compiled without
        # the trial and the tests never saw the finding.
        program = ROOT / "tests/programs/optional/optional_subclass_call.py"
        for site, what in (("verify", "bad IR in @f.need, block entry: injected finding"),
                           ("pass", "charslots requires an injected contract in @f.need"),
                           ("machine", "bad IR in @f.need, block entry: injected machine finding")):
            with self.subTest(site=site):
                error = self.compile(program, "1", site=site, functions=["@f.need"], when="trial")
                self.assertEqual(error.status, 1)
                self.assertEqual(error.stderr, f"{program}:0: error: internal error: {what}\n")
        # (an exception of the verifier's in a trial is the compiler's too)
        raised = self.compile(program, "1", site="verify", functions=["@f.need"], when="trial", how="exception")
        self.assertNotEqual(raised.status, 0)
        self.assertIn("KeyError: 'injected'", raised.stderr)

    def test_a_finding_in_the_ir_that_is_kept_warns_once(self):
        program = ROOT / "tests/programs/optional/optional_subclass_call.py"
        warning = f"pystachy: warning: internal check failed in @f.need (block entry: injected finding){ADVICE}\n"
        # (first met inside a trial that the driver keeps)
        off = self.compile(program, "0")
        kept = self.compile(program, "warn", site="verify", functions=["@f.need"], when="trial")
        self.assertEqual((kept.status, kept.stderr), (0, warning))
        self.assertEqual((kept.ir, kept.record["warned"], kept.record["calls"]), (off.ir, True, {"@f.need": 1}))
        default = self.compile(program, None, site="verify", functions=["@f.need"], when="trial")
        self.assertEqual((default.status, default.stderr),
                         (1, f"pystachy: error: internal check failed in @f.need (block entry: injected finding){FATAL}\n"))
        # (met in a trial that is discarded and again in the attempt that replaces it: one warning,
        # of the attempt whose IR is the result)
        off = self.compile(program, "0", then="fail-trial")
        again = self.compile(program, "warn", site="verify", functions=["@f.need"], then="fail-trial")
        self.assertEqual((again.status, again.stderr), (0, warning))
        self.assertTrue(again.record["found_in_trial"])
        self.assertEqual((again.ir, again.record["warned"], again.record["calls"]), (off.ir, True, {"@f.need": 2}))

    def test_runtime_py_is_verified_only_on_request(self):
        runtime = ROOT / "runtime.py"
        off = self.compile(runtime, "0", runtime=True)
        default = self.compile(runtime, None, runtime=True)
        warned = self.compile(runtime, "warn", runtime=True)
        checked = self.compile(runtime, "1", runtime=True)
        for compiled in (off, default, warned, checked):
            self.assertEqual((compiled.status, compiled.stderr, compiled.ir), (0, "", off.ir))
        self.assertEqual((off.record["verified"], default.record["verified"], warned.record["verified"]), (0, 0, 0))
        self.assertGreater(checked.record["verified"], 100)


if __name__ == "__main__":
    unittest.main()
