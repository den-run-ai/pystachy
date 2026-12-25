"""The bootstrap's one-attempt check and the tool that names and records inference restarts."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "tools/self_compile_once.sh"
TOOL = ROOT / "tools/inference_restarts.py"

# A loop variable reused for another key type: the second loop's store restarts the program.
REUSED = """\
def run(names: list[str], ids: dict[int, bool]) -> None:
    keeps: dict[str, bool] = {}
    seen: dict[int, bool] = {}
    for k in names:
        keeps[k] = True
    for k in ids:
        seen[k] = True
    print(len(keeps), len(seen))


run(["a"], {1: True})
"""
RENAMED = REUSED.replace("for k in ids:\n        seen[k]", "for n in ids:\n        seen[n]")
# A field that its class's declaration types int, given a str: declared before any body is
# compiled, so no body holds its first read and the program is compiled again (#1804)
WIDENED = """\
class Box:
    def __init__(self) -> None:
        self.v = 0


b = Box()
b.v = "x"
print(b.v)
"""

# A stand-in for a bootstrap stage: FAKE_ATTEMPTS attempt records, a message and FAKE_STATUS.
FAKE = """#!/bin/sh
i=0
while [ "$i" -lt "${FAKE_ATTEMPTS:-1}" ]; do
  [ "${PYSTACHY_TIMING:-}" = 1 ] && printf 'pystachy-timing\\tprogram.attempt\\t0.5\\n' >&2
  i=$((i + 1))
done
[ "${PYSTACHY_TIMING:-}" = 1 ] && printf 'pystachy-timing\\tprogram.frontend\\t1.5\\n' >&2
echo "compiler message" >&2
echo "; $*" > "$4"
exit "${FAKE_STATUS:-0}"
"""


def environment(**extra):
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
    return env | extra


class SelfCompileOnce(unittest.TestCase):
    def check(self, **extra):
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "compiler"
            fake.write_text(FAKE)
            fake.chmod(0o755)
            out = Path(directory) / "stage3.ll"
            result = subprocess.run([str(CHECK), str(fake), str(out)], cwd=ROOT, env=environment(**extra),
                                    capture_output=True, text=True, timeout=30)
            return result, out.read_text() if out.exists() else None

    def test_one_attempt_passes_and_keeps_other_messages(self):
        result, ir = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "compiler message\n")
        self.assertTrue(ir.startswith("; ir pystachy.py -o "), ir)

    def test_restarts_fail_and_name_the_tool(self):
        for attempts in ("0", "2", "3"):
            with self.subTest(attempts=attempts):
                result, _ = self.check(FAKE_ATTEMPTS=attempts)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(f"took {attempts} type-inference attempts", result.stderr)
                self.assertIn("tools/inference_restarts.py", result.stderr)

    def test_compiler_failure_keeps_its_status_and_messages(self):
        result, _ = self.check(FAKE_STATUS="7")
        self.assertEqual(result.returncode, 7)
        self.assertEqual(result.stderr, "compiler message\n")

    def test_caller_timing_records_pass_through(self):
        result, _ = self.check(PYSTACHY_TIMING="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.count("pystachy-timing\tprogram.attempt\t"), 1)
        self.assertIn("pystachy-timing\tprogram.frontend\t", result.stderr)
        self.assertIn("compiler message\n", result.stderr)


class InferenceRestarts(unittest.TestCase):
    def restarts(self, source):
        with tempfile.TemporaryDirectory() as directory:
            program = Path(directory) / "program.py"
            program.write_text(textwrap.dedent(source))
            return subprocess.run([sys.executable, str(TOOL), str(program)], cwd=ROOT, env=environment(),
                                  capture_output=True, text=True, timeout=120)

    def test_library_imports_need_one_attempt(self):
        # (a restart in lib/ compiles every program that imports it twice: threading's _RLock.acquire
        # returned 1 and then a bool, a join each program found again, #1804)
        for module in ("threading", "logging"):
            with self.subTest(module=module):
                result = self.restarts(f"import {module}\n")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stdout, "1 inference attempt\n")

    def test_names_the_join_that_restarted(self):
        result = self.restarts(WIDENED)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len([line for line in lines if line.startswith("restart ")]), 1, result.stdout)
        # (the join's first read is prepare's, in a declaration: the next attempt starts at mark A)
        self.assertRegex(lines[0], r"^restart 1 \(a round from mark A\): Rejoin")
        self.assertEqual(lines[1], "  join field:Box.v: union[int,str]")
        self.assertEqual(lines[-1], "2 inference attempts")

    def test_names_the_selectors_that_restarted(self):
        # (a template's returns that no union joins report their error with the selectors that
        # NeedSelectors compiles the next attempt with, Gen.err's marks: the hook passes them on)
        result = subprocess.run([sys.executable, str(TOOL), "tests/programs/inference/select_result_two.py"], cwd=ROOT,
                                env=environment(), capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertRegex(lines[0], r"^restart 1 \(a round from mark A\): NeedSelectors after ")
        self.assertEqual(lines[-1], "2 inference attempts")

    def test_a_join_normalizing_read_restarts_from_prepare(self):
        # (prepare's normalizing reads the storage of a recursive alias's Callable: the next
        # attempt normalizes again, as it would make the alias's members otherwise, #1908; the
        # one join its code finds, the items of list[int], widens every alias at once)
        program = ROOT / "tests/programs/classes/builtin_subclass_storage_callable_recursive_alias.py"
        result = self.restarts(program.read_text())
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual([line for line in lines if line.startswith("restart ")], ["restart 1: Rejoin"], result.stdout)
        self.assertEqual(lines[1], "  join items:list[int]: union[Stack,list[int]]")
        self.assertEqual(lines[-1], "2 inference attempts")

    def test_a_join_its_function_found_and_read_first_compiles_once(self):
        # (run found k's join and made its first read: run alone is compiled again, joins_again)
        result = self.restarts(REUSED)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "1 inference attempt\n")

    def test_library_cursors_need_no_join(self):
        # (lib's decimal format spec and the json_repair port's number scan annotate the locals and
        # field that their promoting modules widen to a promoting int: inference found each only by
        # compiling every program that reaches them a second time, #1804)
        result = self.restarts('from decimal import Decimal\nprint(format(Decimal("1.25"), ">8.1f"))\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "1 inference attempt\n")
        repair = subprocess.run([sys.executable, str(TOOL), "tests/programs/apps/port_json_repair_depth.py"], cwd=ROOT,
                                env=environment(PYSTACHY_PATH=str(ROOT / "ports")), capture_output=True, text=True,
                                timeout=300)
        self.assertRegex(repair.stdout, r"\d+ inference attempts?\n$", repair.stdout + repair.stderr)
        self.assertNotIn(" join ", repair.stdout)

    def test_distinct_names_need_one_attempt(self):
        # (the negative control: the same program with the second loop's variable renamed)
        result = self.restarts(RENAMED)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "1 inference attempt\n")


class CorpusRecord(unittest.TestCase):
    def record(self, sources):
        with tempfile.TemporaryDirectory() as directory:
            names = []
            for name, source in sources.items():
                (Path(directory) / name).write_text(textwrap.dedent(source))
                names.append(str(Path(directory) / name))
            out = Path(directory) / "rec.json"
            result = subprocess.run([sys.executable, str(TOOL), "--record", str(out), "--jobs", "2"] + names,
                                    cwd=ROOT, env=environment(), capture_output=True, text=True, timeout=300)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            rec = json.loads(out.read_text())
            return {Path(name).name: rec[name] for name in names}, result.stdout

    def test_records_each_restart_and_the_final_state(self):
        rec, summary = self.record({"widened.py": WIDENED, "reused.py": REUSED, "renamed.py": RENAMED,
                                    "bad.py": "x: int = 'a'\n"})
        widened, reused, renamed, bad = rec["widened.py"], rec["reused.py"], rec["renamed.py"], rec["bad.py"]
        self.assertEqual((widened["status"], widened["attempts"]), (0, 2))
        self.assertEqual([found["cause"] for found in widened["restarts"]], ["join"])
        [(key, value)] = widened["restarts"][0]["joins"].items()
        self.assertEqual((key, value), ("field:Box.v", "union[int,str]"))
        # (its first read was made while declaring Box, before any function: compiled again)
        self.assertEqual(widened["restarts"][0]["first_reads"][key].split(" ")[0], "prepare")
        # (the last attempt compiled with the join it found as a hint, and nothing else)
        self.assertEqual(widened["final"]["joins"], {key: value})
        self.assertEqual(widened["final"]["declines"], [])
        self.assertEqual(len(widened["seconds"]), 2)
        # (the attempt after it was a round from mark A: normalizing kept, the rest compiled again)
        self.assertEqual((widened["restarts"][0]["round"], widened["mark_rounds"]), (True, 1))
        # (run found k's join and made its first read: compiled again in place, joins_again)
        self.assertEqual((reused["status"], reused["attempts"], reused["restarts"]), (0, 1, []))
        [(key, value)] = reused["final"]["joins"].items()
        self.assertRegex(key, r"run\|k$")
        self.assertEqual(value, "union[int,str]")
        self.assertEqual((renamed["status"], renamed["attempts"], renamed["restarts"]), (0, 1, []))
        self.assertEqual(renamed["final"]["joins"], {})
        self.assertEqual(bad["status"], 1)
        self.assertIn(": error: ", bad["error"])
        self.assertIn("4 programs, 1 restarted, 1 restarts", summary)
        self.assertIn("      1 join", summary)
        self.assertIn("of them 1 rounds from mark A, 0 from the start", summary)

    def test_handlers_load_again_in_the_first_attempt(self):
        # (a load that keeps optional imports' except clauses loads the program again before any of
        # it compiles, driver.load_program: no restart. Where the program then does not compile, the
        # trial ends and it compiles from the start keeping none, as before; here after a round
        # from mark A for a join its code found)
        optional = ROOT / "tests/programs/optional"
        rec, summary = self.record({name: (optional / name).read_text()
                                    for name in ("optional_subclass_call.py", "optional_subclass_fallback.py")})
        kept, fallback = rec["optional_subclass_call.py"], rec["optional_subclass_fallback.py"]
        self.assertEqual((kept["status"], kept["attempts"], kept["restarts"]), (0, 1, []))
        self.assertEqual(len(kept["final"]["handlers"]), 3)
        self.assertEqual((fallback["status"], fallback["attempts"]), (0, 3))
        self.assertEqual([found["cause"] for found in fallback["restarts"]], ["join", "handlers-failed"])
        self.assertEqual(fallback["final"]["handlers"], [])
        self.assertIn("2 programs, 1 restarted, 2 restarts", summary)
        self.assertIn("1 loaded again in their first attempt to keep optional-import handlers", summary)
        # (and by the driver's own count, not the tool's: one Gen, two loads)
        count = textwrap.dedent("""
            import sys
            sys.path.insert(0, sys.argv[1])
            from src.pystachy_compiler import diagnostics, driver
            made, loads = [], []
            attempt_gen, program = driver.attempt_gen, driver.Loader.program
            driver.attempt_gen = lambda *args: made.append(1) or attempt_gen(*args)
            driver.Loader.program = lambda *args: loads.append(1) or program(*args)
            path = sys.argv[2]
            diagnostics.SRC = path
            driver.compile_program(path, open(path).read(), driver.program_dirs(path, sys.argv[1]), "")
            print(len(made), len(loads))
        """)
        result = subprocess.run([sys.executable, "-c", count, str(ROOT), str(optional / "optional_subclass_call.py")],
                                cwd=ROOT, env=environment(), capture_output=True, text=True, timeout=120)
        self.assertEqual(result.stdout, "1 2\n", result.stdout + result.stderr)

    def test_oracle_compiles_once_from_the_final_facts(self):
        with tempfile.TemporaryDirectory() as directory:
            names = []
            for name, text in (("widened.py", WIDENED), ("renamed.py", RENAMED)):
                (Path(directory) / name).write_text(text)
                names.append(str(Path(directory) / name))
            out = Path(directory) / "oracle.json"
            result = subprocess.run([sys.executable, str(TOOL), "--oracle", str(out), "--jobs", "2"] + names,
                                    cwd=ROOT, env=environment(), capture_output=True, text=True, timeout=300)
            rec = json.loads(out.read_text())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        widened, renamed = rec[names[0]], rec[names[1]]
        self.assertEqual((widened["attempts"], widened["seeded_attempts"], widened["same"]), (2, 1, True))
        [(key, value)] = widened["facts"]["hints"].items()
        self.assertEqual((key, value), ("field:Box.v", "union[int,str]"))
        self.assertEqual(renamed, {"status": 0, "attempts": 1})
        self.assertEqual(result.stdout.splitlines()[:2], [
            "2 programs, 1 restarted",
            "1 of 1 compile once from their final facts to the same IR",
        ])

    def test_oracle_rejects_once_from_the_final_facts_with_the_same_messages(self):
        # (a program rejected after a restart, a join: rejected again from the facts, in one attempt
        # and with the same message; --counts writes the totals the backout groups record)
        name = "tests/errors/numbers/float_field_str.py"
        with tempfile.TemporaryDirectory() as directory:
            out, counts = Path(directory) / "oracle.json", Path(directory) / "counts.json"
            result = subprocess.run([sys.executable, str(TOOL), "--oracle", str(out), "--counts", str(counts), name],
                                    cwd=ROOT, env=environment(), capture_output=True, text=True, timeout=300)
            rec, totals = json.loads(out.read_text())[name], json.loads(counts.read_text())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((rec["status"], rec["attempts"], rec["seeded_status"], rec["seeded_attempts"], rec["same"]),
                         (1, 2, 1, 1, True))
        self.assertEqual(len(rec["errors"]), 1)
        self.assertEqual(rec["seeded_errors"], rec["errors"])
        self.assertEqual(totals, {"programs": 1, "restarted": 1, "rejected": 1, "same": 1, "unfinished": 0})
        self.assertIn("1 of 1 rejected after a restart are rejected once from their final facts with the same messages",
                      result.stdout)

    def test_oracle_reports_a_failed_restart_and_fails_an_unfinished_comparison(self):
        import importlib.util
        from unittest.mock import patch
        spec = importlib.util.spec_from_file_location("inference_restarts_tool", TOOL)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        same = {"status": 0, "attempts": 2, "seeded_attempts": 1, "seeded_status": 0, "same": True}
        rejected = {"status": 1, "attempts": 2, "seeded_attempts": 1, "seeded_status": 1, "same": True}
        cases = {
            # (a program rejected after a restart is compared too: by its status and messages)
            "failed": ({"a.py": same, "b.py": rejected}, False),
            "failed differently": ({"a.py": same, "b.py": rejected | {"same": False}}, True),
            "failed in more attempts": ({"a.py": same, "b.py": rejected | {"seeded_attempts": 2}}, True),
            # (a comparison that timed out or crashed is no evidence: the oracle fails)
            "timeout": ({"a.py": same, "b.py": {"status": "timeout"}}, True),
            "crashed": ({"a.py": same, "b.py": {"status": "crashed", "error": "boom"}}, True),
        }
        for label, (results, wrong) in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as directory:
                with patch.object(tool, "oracle_file", lambda name, timeout, results=results: results[name]):
                    lines, failed = tool.oracle(str(Path(directory) / "oracle.json"), list(results), 1, 60)
                self.assertEqual(failed, wrong, lines)
                self.assertIn("1 of 1 compile once from their final facts to the same IR", lines)
                # (and a comparison that failed, or did not finish, names its program)
                self.assertEqual(any("b.py" in line for line in lines), wrong, lines)

    def test_compare_fails_only_where_a_program_needs_more_attempts(self):
        def run(attempts, joins, rounds=0):
            restarts = [{"cause": "join", "round": i < rounds} for i in range(attempts - 1)]
            return {"status": 0, "attempts": attempts, "seconds": [0.1] * attempts, "restarts": restarts,
                    "final": {"joins": joins, "declines": []}}

        base = {"a.py": run(1, {}), "b.py": run(3, {"k": "union[int,str]"}), "c.py": run(2, {"k": "int+"})}
        head = {"a.py": run(2, {"k": "int+"}), "b.py": run(1, {"k": "union[int,str]"}), "c.py": run(2, {"k": "int+"}, 1)}
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for name, rec in (("base", base), ("head", head)):
                paths.append(Path(directory) / f"{name}.json")
                paths[-1].write_text(json.dumps(rec))
            worse = subprocess.run([sys.executable, str(TOOL), "--compare", str(paths[0]), str(paths[1])],
                                   cwd=ROOT, env=environment(), capture_output=True, text=True, timeout=60)
            same = subprocess.run([sys.executable, str(TOOL), "--compare", str(paths[1]), str(paths[1])],
                                  cwd=ROOT, env=environment(), capture_output=True, text=True, timeout=60)
        self.assertEqual(worse.returncode, 1, worse.stdout + worse.stderr)
        self.assertEqual(worse.stdout.splitlines(), [
            "a.py: more attempts 1 -> 2 (join)",
            "a.py: final joins changed",
            "b.py: fewer attempts 3 -> 1",
            "c.py: rounds from mark A 0 -> 1 of 1 restarts",
        ])
        self.assertEqual(same.returncode, 0, same.stdout + same.stderr)
        self.assertEqual(same.stdout, "no program's attempts or final state changed\n")


# A failure that a trial meets (here at the start of the attempt that keeps optional imports' except
# clauses, optional_subclass_call.py's first) ends the trial, and the program compiles from the start
# without it (driver.compile_program), unless PYSTACHY_IRCHECK=1, as in tests and verification: then
# an internal error or an exception other than the trial's own failure (diagnostics.Untried) ends the
# compilation as it would without the trial (diagnostics.STRICT_TRIALS), so a compiler bug that only
# a trial reaches is not compiled around
INJECT = """\
import sys
sys.path.insert(0, sys.argv[1])
from src.pystachy_compiler import diagnostics, driver
from src.pystachy_compiler.gen import Gen
program, injected = Gen.program, []


def failing(gen, mods):
    if diagnostics.TRIAL and not injected:
        injected.append(sys.argv[3])
        if sys.argv[3] == "internal":
            diagnostics.fail("internal error: injected", 0)
        elif sys.argv[3] == "user":
            diagnostics.fail("an error the trial makes", 0)
        else:
            raise KeyError("injected")
    return program(gen, mods)


Gen.program = failing
path = sys.argv[2]
diagnostics.SRC = path
driver.compile_program(path, open(path).read(), driver.program_dirs(path, sys.argv[1]), "")
print("compiled after", injected)
"""


class TrialFailures(unittest.TestCase):
    def compile(self, failure, **extra):
        program = ROOT / "tests/programs/optional/optional_subclass_call.py"
        return subprocess.run([sys.executable, "-c", INJECT, str(ROOT), str(program), failure], cwd=ROOT,
                              env=environment(**extra), capture_output=True, text=True, timeout=300)

    def test_a_trial_failure_compiles_without_the_trial(self):
        # (by default, where the IR is verified and a finding warns, and with the check off)
        for setting in ({}, {"PYSTACHY_IRCHECK": "0"}):
            for failure in ("internal", "user", "exception"):
                with self.subTest(failure=failure, **setting):
                    result = self.compile(failure, **setting)
                    self.assertEqual((result.returncode, result.stdout, result.stderr),
                                     (0, f"compiled after ['{failure}']\n", ""))

    def test_checked_compilations_report_a_trial_internal_error(self):
        result = self.compile("internal", PYSTACHY_IRCHECK="1")
        self.assertEqual((result.returncode, result.stdout), (1, ""), result.stdout + result.stderr)
        self.assertIn("error: internal error: injected", result.stderr)
        result = self.compile("exception", PYSTACHY_IRCHECK="1")
        self.assertEqual((result.returncode, result.stdout), (1, ""), result.stdout + result.stderr)
        self.assertIn("KeyError: 'injected'", result.stderr)
        # (the trial's own failure still compiles without it)
        result = self.compile("user", PYSTACHY_IRCHECK="1")
        self.assertEqual((result.returncode, result.stdout), (0, "compiled after ['user']\n"),
                         result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
