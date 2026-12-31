"""Exercise Lean workflow selection, corpus placement and dependency coverage."""

import ast
from collections import Counter
import os
import re
import shlex
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

from test_workflow_limits import matrix_rows


ROOT = Path(__file__).resolve().parents[1]


class LeanBoundaryWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflow = yaml.load((ROOT / ".github/workflows/lint.yml").read_text(), Loader=yaml.BaseLoader)
        cls.selector = next(step["run"] for step in workflow["jobs"]["lint"]["steps"]
                            if step.get("id") == "lean-boundary")

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.repo = self.directory / "repo"
        self.repo.mkdir()
        self.sequence = 0
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("config", "user.name", "Workflow test")
        self.git("config", "user.email", "workflow@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", "/dev/null")
        self.commit_file("README.md")

    def git(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.repo, check=True,
                              capture_output=True, text=True, timeout=10)

    def commit_file(self, name):
        self.sequence += 1
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"fixture revision {self.sequence}\n")
        self.git("add", "--", name)
        self.git("commit", "--quiet", "-m", f"Change {name}")

    def merge_pr(self, *names):
        branch = f"pr-{self.sequence}"
        self.git("checkout", "--quiet", "-b", branch)
        for name in names:
            self.commit_file(name)
        self.git("checkout", "--quiet", "main")
        self.git("merge", "--quiet", "--no-ff", "--no-edit", branch)

    def selected(self, event="pull_request", repo=None):
        output = self.directory / "github-output"
        output.write_text("")
        env = dict(os.environ, GITHUB_EVENT_NAME=event, GITHUB_OUTPUT=str(output))
        completed = subprocess.run(
            ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", self.selector],
            cwd=repo or self.repo, env=env, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        result = output.read_text()
        self.assertIn(result, ("run=true\n", "run=false\n"))
        return result == "run=true\n"

    def selects_matrix_row(self, condition, row, event="pull_request"):
        # Evaluate only the literal comparisons, startsWith and Boolean operators in these guards.
        condition = re.sub(r"startsWith\(matrix.group, '([^']*)'\)",
                           lambda match: str(row["group"].startswith(match[1])), condition)
        for key in ("group", "machine"):
            condition = condition.replace("matrix." + key, repr(row[key]))
        condition = condition.replace("github.event_name", repr(event))
        condition = condition.replace("&&", " and ").replace("||", " or ")
        expression = ast.parse(condition, mode="eval")
        allowed = (ast.Expression, ast.BoolOp, ast.Compare, ast.Constant, ast.And, ast.Or, ast.Eq, ast.NotEq)
        self.assertTrue(all(isinstance(node, allowed) for node in ast.walk(expression)), condition)
        return eval(compile(expression, "<Lean workflow condition>", "eval"), {"__builtins__": {}}, {})

    def test_documentation_only_pr_skips_lean(self):
        self.merge_pr("docs/typed-ir.md", "README.md")
        self.assertFalse(self.selected())

    def test_compiler_change_in_earlier_pr_commit_runs_lean(self):
        self.merge_pr("src/pystachy_compiler/dynamic.py", "docs/typed-ir.md")
        self.assertTrue(self.selected())

    def test_adapter_inspection_tests_and_pins_run_lean(self):
        for name in ("tools/check_lean_boundary.py", "tools/check_lean_access.py", "tools/test_lean_access.py",
                     "tools/inspect_compiler.py", "wasm/tir_wasm.py",
                     "tools/test_lean_boundary_workflow.py", "pystachy.py",
                     "tools/check_lean_storage.py", "tools/check_lean_storage_corpus.py",
                     "tools/test_lean_storage.py", "tools/test_lean_storage_corpus.py",
                     "tools/test_lean_layout_metadata.py", "tools/check_lean_corpus.py",
                     "tools/lean_boundary/PystachyBoundary.lean", "tools/lean_boundary/PystachyInt.lean",
                     "tools/check_lean_int.py", "tools/test_lean_int.py", "Makefile",
                     "tools/check_lean_effects.py", "tools/check_lean_inline.py", "tools/test_lean_inline.py",
                     "tools/check_lean_guards.py", "tools/check_lean_guard_corpus.py",
                     "tools/test_lean_guards.py", "tools/test_lean_effects.py",
                     "tools/test_lean_range_bounds.py", "tools/test_lean_closure_cells.py",
                     ".github/workflows/lint.yml", "tools/requirements-dev.txt", ".python-version"):
            with self.subTest(path=name):
                self.merge_pr(name)
                self.assertTrue(self.selected())

    def test_main_push_and_manual_run_check_after_documentation_commit(self):
        self.commit_file("src/pystachy_compiler/dynamic.py")
        self.commit_file("docs/typed-ir.md")
        for event in ("push", "workflow_dispatch"):
            with self.subTest(event=event):
                self.assertTrue(self.selected(event))

    def test_lint_runs_every_boundary_group_once_and_requires_selected_checkers(self):
        lint = yaml.load((ROOT / ".github/workflows/lint.yml").read_text(), Loader=yaml.BaseLoader)
        steps = lint["jobs"]["lint"]["steps"]
        builds = [step for step in steps if "lake build" in step.get("run", "")]
        self.assertEqual(len(builds), 1)
        build = builds[0]
        self.assertEqual(build["if"], "steps.lean-boundary.outputs.run == 'true'")
        self.assertIn("cd tools/lean_boundary\n", build["run"])
        self.assertNotIn("continue-on-error", build)
        checks = [step for step in steps if "check-fast" in step.get("run", "")]
        self.assertEqual(len(checks), 1)
        check = checks[0]
        # Lint runs check-fast beside its two control suites (#1525).
        self.assertIn("python3 tools/lint_controls.py --make 'check-fast lint' ", check["run"])
        self.assertNotIn("if", check)
        self.assertNotIn("continue-on-error", check)
        self.assertLess(steps.index(build), steps.index(check))
        self.assertEqual(check["env"]["LEAN_BOUNDARY_REQUIRED"],
                         "${{ steps.lean-boundary.outputs.run != 'false' && '1' || '' }}")
        commands = "\n".join(step.get("run", "") for step in steps)
        self.assertNotIn("make check-lean-boundary", commands)

        def patterns(target):
            # Expand the actual make targets without invoking their tests or LLVM.
            result = subprocess.run(["make", "--dry-run", "--no-print-directory", target,
                                     "PY=python3", "PYSTACHY_LLVM=/unused"],
                                    cwd=ROOT, capture_output=True, text=True, check=True, timeout=10)
            found = []
            for line in result.stdout.splitlines():
                args = shlex.split(line)
                if "unittest" in args and "-p" in args:
                    found.append(args[args.index("-p") + 1])
            return Counter(found)

        boundary, fast = patterns("check-lean-boundary"), patterns("check-fast")
        self.assertTrue(boundary)
        self.assertEqual({pattern: fast[pattern] for pattern in boundary}, boundary)
        self.assertTrue(all(count == 1 for count in boundary.values()))

    def test_corpus_proof_uses_pr_opt_in_and_full_gc_jit_with_the_same_lean(self):
        def lean_step(steps, command):
            return next(step for step in steps if command in step.get("run", ""))
        lint = yaml.load((ROOT / ".github/workflows/lint.yml").read_text(), Loader=yaml.BaseLoader)
        ci = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
        verification = ci["jobs"]["verification"]
        boundary = lean_step(lint["jobs"]["lint"]["steps"], "lake build")
        corpus = lean_step(verification["steps"], "make check-lean-corpus")
        # Both jobs use one checksum-validating helper, caching only the pinned archive.
        import setup_lean
        for job in (lint["jobs"]["lint"], verification):
            caches = [step for step in job["steps"] if step.get("uses", "").startswith("actions/cache@")]
            self.assertEqual(len(caches), 1)
            self.assertEqual(caches[0]["with"]["path"], "~/.cache/pystachy/lean")
            self.assertTrue(caches[0]["with"]["key"].endswith(setup_lean.SHA256))
            self.assertNotIn("restore-keys", caches[0]["with"])
        for step in (corpus, boundary):
            self.assertIn('python3 tools/setup_lean.py --output "$lean_boundary_dir"', step["run"])
            self.assertIn('PATH="$lean_bin:$PATH"', step["run"])
        self.assertEqual(corpus["if"], "matrix.machine == 'x86_64' && "
                                       "(matrix.group == 'gc-jit-1' || matrix.group == 'gc-ir-0' || matrix.group == 'gc-ir-1' || "
                                       "matrix.group == 'gc-ir-2' || matrix.group == 'gc-ir-3' || matrix.group == 'scaling' || "
                                       "matrix.group == 'python-int-optin-2' || matrix.group == 'native-aot-1')")
        # (a PR's bounded proofs run in its lightest AOT quarter, which full runs do not have)
        for event in ("pull_request", "push", "workflow_dispatch"):
            with self.subTest(event=event):
                selected = [(row["machine"], row["group"]) for row in matrix_rows(verification, event)
                            if self.selects_matrix_row(corpus["if"], row, event)]
                self.assertEqual(set(selected), {("x86_64", "native-aot-1")} if event == "pull_request" else
                                 {("x86_64", "gc-jit-1"), ("x86_64", "gc-ir-0"), ("x86_64", "gc-ir-1"), ("x86_64", "gc-ir-2"),
                                  ("x86_64", "gc-ir-3"), ("x86_64", "scaling"), ("x86_64", "python-int-optin-2")})
        # (four workers, explicitly: the step follows the verify group on an idle four-CPU
        # runner; locally 290 s against 410 s in two, peaking at 2.1 GB)
        self.assertIn("LEAN_CORPUS_FLAGS='--jobs 4 ", corpus["run"])
        # (five fifths of the corpus, in gc-jit-1 and the four gc-ir quarters, each within 15 minutes:
        # a half took gc-ir-0 to 12.4, and a third gc-ir-1 to the limit in run 52935022836)
        for shard in ("0/5", "1/5", "2/5", "3/5", "4/5"):
            self.assertEqual(corpus["run"].count(f"LEAN_CORPUS_FLAGS='--jobs 4 --shard {shard} "), 1)
        self.assertEqual(corpus["run"].count("--shard "), 5)
        # (the promoting-int and storage sweeps in four workers too, as the Lean ratchet runs them:
        # storage in two took scaling to the limit in run 52935022836)
        self.assertIn("LEAN_INT_FLAGS='--jobs 4 ", corpus["run"])
        self.assertIn("LEAN_STORAGE_FLAGS='--jobs 4 ", corpus["run"])
        self.assertEqual(verification["timeout-minutes"], "15")
        self.assertNotIn("continue-on-error", corpus)
        self.assertNotIn("continue-on-error", verification)
        self.assertIn("build/verify/lean-corpus.json", verification["steps"][-1]["with"]["path"])
        self.assertIn("build/verify/lean-storage.json", verification["steps"][-1]["with"]["path"])

    def test_full_storage_proof_uses_the_short_scaling_group(self):
        ci = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
        step = next(step for step in ci["jobs"]["verification"]["steps"]
                    if "make check-lean-storage" in step.get("run", ""))
        self.assertEqual(step["env"]["VERIFY_GROUP"], "${{ matrix.group }}")
        # Execute the real command selector with an inert make, without downloading Lean.
        selector = 'case "$VERIFY_GROUP" in' + step["run"].split('case "$VERIFY_GROUP" in', 1)[1]
        bin_dir = self.directory / "bin"
        bin_dir.mkdir()
        make = bin_dir / "make"
        make.write_text('#!/bin/sh\nprintf "%s\\n" "$1"\n'
                        'if [ "$1" = "check-lean-guards" ]; then printf "%s\\n" "$2"; fi\n')
        make.chmod(0o755)
        for group, expected in (("opt-in", []),
                                ("gc-jit-1", ["check-lean-corpus", "check-lean-int"]),
                                ("gc-ir-0", ["check-lean-corpus"]), ("gc-ir-1", ["check-lean-corpus"]),
                                ("gc-ir-2", ["check-lean-corpus"]), ("gc-ir-3", ["check-lean-corpus"]),
                                ("gc-jit-0", []), ("runtime-cache", []),
                                ("scaling", ["check-lean-storage"]), ("python-int-optin-2", ["check-lean-guards"]),
                                ("python-int-optin-1", []), ("contracts", []),
                                ("native-aot-1", ["check-lean-guards"]), ("native-aot-0", []), ("hosted", [])):
            with self.subTest(group=group):
                env = dict(os.environ, VERIFY_GROUP=group, lean_bin=str(self.directory / "lean-bin"),
                           PATH=str(bin_dir) + os.pathsep + os.environ["PATH"])
                completed = subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", selector],
                                           env=env, capture_output=True, text=True, timeout=10)
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                lines = completed.stdout.splitlines()
                if group in ("python-int-optin-2", "native-aot-1"):
                    flags = lines.pop(lines.index("check-lean-guards") + 1)
                    self.assertTrue(flags.startswith("LEAN_GUARD_FLAGS="))
                    args = shlex.split(flags.removeprefix("LEAN_GUARD_FLAGS="))
                    self.assertEqual(args[:4], ["--jobs", "2", "--report", "build/verify/lean-guards.json"])
                    programs = args[4:]
                    self.assertGreaterEqual(len(programs), 2)
                    self.assertEqual(len(programs), len(set(programs)))
                    self.assertTrue(all((ROOT / path).is_file() for path in programs))
                self.assertEqual(lines, expected)

    def test_corpus_opt_in_and_widening_dependencies_are_pinned_and_installed_before_checks(self):
        ci = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
        verification = ci["jobs"]["verification"]
        steps = verification["steps"]
        dependencies = [step for step in steps if "/^typing_extensions==/p" in step.get("run", "")]
        self.assertEqual(len(dependencies), 1)
        dependency = dependencies[0]
        self.assertIn("tools/requirements-dev.txt", dependency["run"])
        self.assertNotIn("continue-on-error", dependency)
        for command in ("tests/verify.sh", "make check-lean-corpus"):
            probe = next(step for step in steps if command in step.get("run", ""))
            self.assertLess(steps.index(dependency), steps.index(probe))
        for event in ("pull_request", "push", "workflow_dispatch"):
            for row in matrix_rows(verification, event):
                with self.subTest(event=event, **row):
                    # (a PR's opt-in checks of dynamic Any and promoting ints run in native-aot-2, its
                    # annotation widening in opt-in)
                    opted = row["group"] == "opt-in" or row["group"].startswith(
                        ("dynany-optin-", "python-int-optin-")) or (event == "pull_request" and row["group"] == "native-aot-2")
                    lean_full = row["machine"] == "x86_64" and row["group"] in ("gc-jit-1", "gc-ir-0", "gc-ir-1", "gc-ir-2", "gc-ir-3")
                    widening_full = event != "pull_request" and row["group"] == "runtime-cache"
                    self.assertEqual(self.selects_matrix_row(dependency["if"], row, event), opted or lean_full or widening_full)

    def test_missing_merge_parent_runs_lean(self):
        self.merge_pr("docs/typed-ir.md")
        shallow = self.directory / "shallow"
        self.git("clone", "--quiet", "--depth=1", self.repo.as_uri(), str(shallow))
        self.assertTrue(self.selected(repo=shallow))


if __name__ == "__main__":
    unittest.main()
