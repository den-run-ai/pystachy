"""ARM PR evidence must be native, current, complete and required by the aggregate."""
import copy
import json
import os
from pathlib import Path
import platform
import tempfile
import unittest
from unittest import mock

import pr_arm_verification as arm
import test_verification_bootstrap as bootstrap_tests
from test_workflow_limits import matrix_rows, require_pr_budget, workflows
import verification_bootstrap as bundle


class ArmReportTests(unittest.TestCase):
    def setUp(self):
        # Reuse the real producer/bundle fixture, not a stubbed validator.
        machine = mock.patch.object(platform, "machine", return_value="aarch64")
        machine.start()
        self.addCleanup(machine.stop)
        fixture = bootstrap_tests.BootstrapBundleTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.root = fixture.root
        (self.root / ".python-version").write_text(platform.python_version() + "\n")
        self.case = "tests/programs/runtime/arm_boundary.py"
        (self.root / self.case).parent.mkdir(parents=True)
        (self.root / self.case).write_text("print(1)\n")
        fixture.git("add", ".python-version", self.case)
        fixture.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "ARM inputs")
        fixture.current = bundle.identity(self.root)
        fixture.report["git"]["commit"] = fixture.current["commit"]
        data = b"\x7fELF\x02\x01" + bytes(12) + (183).to_bytes(2, "little") + bytes(44)
        (fixture.work / "pystachy2").write_bytes(data)
        fixture.report["steps"][0]["native_compiler_bytes"] = len(data)
        fixture.write_report(fixture.report)
        bundle.export_bundle(fixture.directory, self.root)
        self.base = fixture.current["commit"]
        self.selected = {"schema": 1, "profile": "pr", "selector": "fixture",
                         "base_commit": self.base, "cases": [self.case]}
        for patch in (
            mock.patch.object(arm, "ARM_CASES", (self.case,)),
            mock.patch.object(arm.ci_sample, "manifest", return_value=self.selected.copy()),
            mock.patch.object(arm, "abi_suite", side_effect=lambda _: unittest.TestSuite(
                [unittest.FunctionTestCase(lambda: None), unittest.FunctionTestCase(lambda: None)])),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        manifest = bundle.read_json((fixture.directory / "manifest.json").read_bytes())
        self.report = {"schema": 1, "profile": arm.PROFILE, "result": "pass",
                       "bootstrap_manifest": manifest,
                       "bootstrap": bundle.read_json((self.root / "build/verification.json").read_bytes()),
                       "compiler": {"machine": arm.compiler_machine(data), "sha256": bundle.digest(data)},
                       "selection": arm.selection(self.root, self.base), "steps": []}
        for name in ("native", "gc"):
            self.report["steps"].append({"name": name, "result": "pass", "expected": 2,
                                         "passed": 2, "failed": 0, "modes": ["jit", "aot"],
                                         "program_gc_interval": 1 if name == "gc" else 0})
        self.report["steps"].extend([
            {"name": "runtime-abi", "result": "pass", "passed": 2, "expected": 2, "failed": 0, "skipped": 0},
            {"name": "runtime-table", "result": "pass", "entries": 10, "exception_classes": 2},
        ])

    def check(self, report=None):
        arm.validate(self.report if report is None else report, self.root, self.base)

    def test_complete_native_report_passes(self):
        self.check()

    def test_missing_failed_or_partial_stage_cannot_pass(self):
        for index in range(len(self.report["steps"])):
            for action in ("missing", "failed", "partial"):
                report = copy.deepcopy(self.report)
                if action == "missing":
                    report["steps"].pop(index)
                elif action == "failed":
                    report["steps"][index]["result"] = "fail"
                elif index < 3:
                    report["steps"][index]["passed"] -= 1
                else:
                    report["steps"][index]["entries"] = 0
                with self.subTest(index=index, action=action), self.assertRaises(ValueError):
                    self.check(report)

    def test_wrong_architecture_run_and_source_are_rejected(self):
        for key, changed in (("machine", "x86_64"), ("commit", "f" * 40),
                             ("tracked_sources_sha256", "f" * 64), ("github_run_id", "other-run"),
                             ("python_version", "3.11.0")):
            report = copy.deepcopy(self.report)
            report["bootstrap_manifest"]["identity"][key] = changed
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(report)
        (self.root / "test-input.txt").write_text("different inputs\n")
        with self.assertRaisesRegex(ValueError, "source identity"):
            self.check()

    def test_reused_or_unproved_bootstrap_is_rejected(self):
        for key, changed in (("bootstrap_reused", True), ("ir_identical", False),
                             ("runtime_ir_identical", False), ("bootstrap_bundle_id", "f" * 64)):
            report = copy.deepcopy(self.report)
            report["bootstrap"]["steps"][0][key] = changed
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(report)

    def test_native_modes_gc_and_abi_controls_cannot_be_omitted(self):
        for index, key, value in ((0, "modes", ["jit"]), (1, "program_gc_interval", 0),
                                  (2, "skipped", 1), (2, "failed", 1)):
            report = copy.deepcopy(self.report)
            report["steps"][index][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.check(report)

    def test_selection_cannot_drop_changed_cases_or_lie_about_its_base(self):
        for key, value in (("cases", []), ("base_commit", "f" * 40)):
            report = copy.deepcopy(self.report)
            report["selection"][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "selection differs"):
                self.check(report)
        with self.assertRaisesRegex(ValueError, "validated PR base"):
            arm.selection(self.root, None)


class ArmRunnerTests(unittest.TestCase):
    def test_x86_executable_cannot_claim_arm(self):
        data = b"\x7fELF\x02\x01" + bytes(12) + (62).to_bytes(2, "little") + bytes(44)
        for candidate in (data, b"not an executable", data[:19]):
            with self.subTest(candidate=candidate), self.assertRaisesRegex(ValueError, "AArch64 ELF"):
                arm.compiler_machine(candidate)

    def test_x86_runner_fails_before_build_and_writes_failed_evidence(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(platform, "machine", return_value="x86_64"):
            root = Path(temp)
            with mock.patch.object(arm.subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, "native Linux aarch64"):
                    arm.qualify(root, "f" * 40)
                run.assert_not_called()
            self.assertEqual(json.loads((root / "build/pr-arm/report.json").read_text())["result"], "fail")

    def test_environment_cannot_reuse_x86_bootstrap_or_disable_checks(self):
        with mock.patch.dict(os.environ, {"VERIFY_BOOTSTRAP_DIR": "/x86", "VERIFY_PROFILE": "pr",
                                         "PYSTACHY_GC": "off", "PYSTACHY_IRCHECK": "0",
                                         "PYSTACHY_LLVM": "/llvm", "PYSTACHY_JOBS": "99"}):
            env = arm.environment(Path("/checkout"))
        for key in ("VERIFY_BOOTSTRAP_DIR", "PYSTACHY_GC", "PYSTACHY_IRCHECK"):
            self.assertNotIn(key, env)
        self.assertEqual(env["VERIFY_PROFILE"], "full")
        self.assertEqual(env["PYSTACHY_JOBS"], "4")
        self.assertEqual(env["PYSTACHY_LLVM"], "/llvm")

    def test_missing_report_fails_the_check_command(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(arm.main(["check", str(Path(temp) / "absent.json")]), 1)

    def assert_workflow(self, found):
        self.assertLessEqual(sum(require_pr_budget(found).values()), 19)
        jobs = found["ci.yml"]["jobs"]
        job = jobs["qualification"]
        self.assertEqual(job["needs"], "bootstrap")
        self.assertEqual(job["if"],
                         "github.event_name != 'pull_request' || needs.bootstrap.outputs.plan_x86_64 == 'code'")
        self.assertEqual(job["runs-on"],
                         "${{ github.event_name == 'pull_request' && 'ubuntu-24.04-arm' || 'ubuntu-24.04' }}")
        self.assertEqual(job["env"]["CI_BASE_SHA"], "${{ needs.bootstrap.outputs.base }}")
        self.assertNotIn("continue-on-error", job)
        for step in job["steps"]:
            self.assertNotIn("continue-on-error", step)
            if step.get("uses", "").startswith("actions/download-artifact"):
                self.assertEqual(step["if"], "github.event_name != 'pull_request'")
        probe = next(step for step in job["steps"] if "pr_arm_verification.py run" in step.get("run", ""))
        self.assertEqual(probe["if"], "github.event_name == 'pull_request'")
        gate = jobs["verify"]
        self.assertIn("qualification", gate["needs"])
        checks = [step for step in gate["steps"] if "pr_arm_verification.py check" in step.get("run", "")]
        downloads = [step for step in gate["steps"] if step.get("with", {}).get("name") == "pr-arm64-verification"]
        self.assertEqual(len(checks), 1)
        self.assertEqual(len(downloads), 1)
        check, download = checks[0], downloads[0]
        self.assertEqual(check["if"], download["if"])
        self.assertEqual(check["if"],
                         "${{ !cancelled() && github.event_name == 'pull_request' && needs.bootstrap.outputs.plan_x86_64 == 'code' }}")
        self.assertNotIn("continue-on-error", download)
        self.assertNotIn("continue-on-error", check)
        self.assertLess(gate["steps"].index(download), gate["steps"].index(check))
        for event in ("push", "workflow_dispatch"):
            self.assertEqual(len(matrix_rows(jobs["verification"], event)), 70)

    def test_workflow_uses_existing_row_and_aggregate_requires_its_artifact(self):
        self.assert_workflow(workflows())

    def test_workflow_controls_reject_removed_skipped_or_advisory_arm_checks(self):
        for mutation in ("remove-check", "skip-check", "advisory-job", "advisory-check", "drop-dependency"):
            found = workflows()
            jobs = found["ci.yml"]["jobs"]
            gate = jobs["verify"]
            check = next(step for step in gate["steps"] if "pr_arm_verification.py check" in step.get("run", ""))
            if mutation == "remove-check":
                gate["steps"].remove(check)
            elif mutation == "skip-check":
                check["if"] = "false"
            elif mutation == "advisory-job":
                jobs["qualification"]["continue-on-error"] = "true"
            elif mutation == "advisory-check":
                check["continue-on-error"] = "true"
            else:
                gate["needs"].remove("qualification")
            with self.subTest(mutation=mutation), self.assertRaises(AssertionError):
                self.assert_workflow(found)


if __name__ == "__main__":
    unittest.main()
