"""Cap PRs below 20 jobs, AOT at four shards, other groups at two, and jobs at 15 minutes.

Also keep pull_request_target out of every workflow: GitHub blocks it by default in public
repositories from 2 December 2026, so a check that such a workflow reports never arrives.
"""

import ast
from collections import Counter
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 15
PR_LIMIT = 19
PR_EVENTS = ("pull_request", "pull_request_target")
PR_AXIS = re.compile(
    r"\$\{\{\s*fromJSON\(github\.event_name\s*==\s*'pull_request'\s*"
    r"&&\s*'([^']*)'\s*\|\|\s*'([^']*)'\)\s*\}\}"
)


def workflows() -> dict:
    paths = sorted(path for suffix in ("*.yml", "*.yaml")
                   for path in (ROOT / ".github/workflows").glob(suffix))
    # BaseLoader preserves "on" and scalar matrix values instead of using YAML 1.1 booleans.
    return {path.name: yaml.load(path.read_text(), Loader=yaml.BaseLoader) for path in paths}


def scalar(value):
    if not isinstance(value, str) or "${{" in value:
        raise ValueError(f"unsupported matrix value: {value!r}")
    return value


def matrix_rows(job: dict, event: str) -> list[dict]:
    """Expand static matrices and the explicit PR/full JSON axes used by CI."""
    if "uses" in job:
        raise ValueError("reusable workflow jobs need an explicit job budget")
    strategy = job.get("strategy", {})
    if not isinstance(strategy, dict):
        raise ValueError("unsupported job strategy")
    if "matrix" not in strategy:
        return [{}]
    matrix = strategy["matrix"]
    if not isinstance(matrix, dict):
        raise ValueError("unsupported dynamic matrix")
    axes = {}
    for name, values in matrix.items():
        if name in ("include", "exclude"):
            continue
        scalar(name)
        if isinstance(values, str):
            match = PR_AXIS.fullmatch(values)
            if not match:
                raise ValueError(f"unsupported dynamic matrix axis: {name}")
            values = json.loads(match[1] if event == "pull_request" else match[2])
        if not isinstance(values, list) or not values:
            raise ValueError(f"matrix axis {name} must be a nonempty list")
        axes[name] = [scalar(value) for value in values]

    filters = {}
    for kind in ("include", "exclude"):
        entries = matrix.get(kind, [])
        if not isinstance(entries, list) or any(not isinstance(entry, dict) for entry in entries):
            raise ValueError(f"unsupported matrix {kind}")
        filters[kind] = [{scalar(key): scalar(value) for key, value in entry.items()} for entry in entries]
    if any(set(entry) - axes.keys() for entry in filters["exclude"]):
        raise ValueError("matrix exclude names an unknown axis")

    originals = [dict(zip(axes, values)) for values in itertools.product(*axes.values())] if axes else []
    originals = [row for row in originals if not any(
        all(row[key] == value for key, value in entry.items()) for entry in filters["exclude"])]
    rows = [dict(row) for row in originals]
    extra = []
    for entry in filters["include"]:
        matched = False
        for original, row in zip(originals, rows):
            # Includes may replace earlier include metadata, never original axis values.
            if all(key not in original or original[key] == value for key, value in entry.items()):
                row.update(entry)
                matched = True
        if not matched:
            extra.append(entry)
    if not rows and not extra:
        raise ValueError("empty matrix")
    return rows + extra


def selected_rows(job: dict, condition: str, event: str) -> list[dict]:
    """Evaluate literal row ownership, rejecting syntax this control cannot model."""
    selected = []
    for row in matrix_rows(job, event):
        expression = re.sub(r"startsWith\(matrix.group, '([^']*)'\)",
                            lambda match, row=row: str(row.get("group", "").startswith(match[1])), condition)
        expression = expression.replace("github.event_name", repr(event))
        for key in ("machine", "group"):
            expression = expression.replace("matrix." + key, repr(row.get(key)))
        expression = ast.parse(expression.replace("&&", " and ").replace("||", " or "), mode="eval")
        allowed = (ast.Expression, ast.BoolOp, ast.Compare, ast.Constant, ast.And, ast.Or, ast.Eq, ast.NotEq)
        if any(not isinstance(node, allowed) for node in ast.walk(expression)):
            raise ValueError("unsupported ownership condition")
        if eval(compile(expression, "<row ownership>", "eval"), {"__builtins__": {}}, {}):
            selected.append(row)
    return selected


def known_skip(condition: str, event: str) -> bool:
    condition = condition.strip()
    if condition.startswith("${{") and condition.endswith("}}"):
        condition = condition[3:-2].strip()
    if condition == "false":
        return True
    match = re.fullmatch(r"github\.event_name\s*(==|!=)\s*'pull_request'", condition)
    if match:
        return (event == "pull_request") != (match[1] == "==")
    return False  # Unknown conditions may run; they cannot reduce the budget.


def pr_job_counts(found: dict) -> tuple[dict, dict]:
    counts, groups = {}, {}
    for filename, workflow in found.items():
        events = workflow.get("on", [])
        if isinstance(events, str):
            events = [events]
        if not isinstance(events, (dict, list)):
            raise ValueError(f"{filename}: unsupported workflow triggers")
        for event in PR_EVENTS:
            if event not in events:
                continue
            # Ignore paths and unknown conditions: a PR can touch every relevant file.
            for name, job in workflow["jobs"].items():
                label = f"{filename}/{event}/{name}"
                rows = matrix_rows(job, event)
                skipped = known_skip(job.get("if", ""), event)
                counts[label] = 1 if skipped else len(rows)  # A skipped job still creates a check row.
                if name == "verification" and not skipped:
                    if any(not row.get("group") for row in rows):
                        raise ValueError(f"{label}: verification matrix needs explicit groups")
                    for group, count in Counter(re.sub(r"-\d+$", "", row["group"]) for row in rows).items():
                        groups[f"{label}/{group}"] = count
                else:
                    groups[label] = counts[label]
    return counts, groups


def require_pr_budget(found: dict) -> dict:
    counts, groups = pr_job_counts(found)
    if sum(counts.values()) > PR_LIMIT:
        raise ValueError(f"PR job budget {sum(counts.values())} exceeds {PR_LIMIT}: {counts}")
    # AOT saturates four local CPUs for almost 14 minutes with two shards. Reallocate
    # retired PR distribution/performance slots to four AOT shards; all other groups stay two.
    over = {name: count for name, count in groups.items()
            if count > (4 if name == "ci.yml/pull_request/verification/native-aot" else 2)}
    if over:
        raise ValueError(f"PR task groups exceed their worker budget: {over}")
    return counts


def require_timeouts(found: dict) -> None:
    for filename, workflow in found.items():
        for name, job in workflow["jobs"].items():
            minutes = job.get("timeout-minutes", "")
            if not isinstance(minutes, str) or not re.fullmatch(r"[1-9][0-9]*", minutes) or int(minutes) > LIMIT:
                raise ValueError(f"{filename}/{name}: timeout-minutes must be 1..{LIMIT}, got {minutes!r}")


class BudgetTests(unittest.TestCase):
    def workflow(self, matrix=None, **job):
        current = {"timeout-minutes": "15", **job}
        if matrix is not None:
            current["strategy"] = {"matrix": matrix, "max-parallel": "2"}
        return {"fixture.yml": {"on": {"pull_request": {"paths": ["only-this-file"]}}, "jobs": {"work": current}}}

    def test_yaml_preserves_on_and_job_timeout_not_step_timeout(self):
        workflow = yaml.load("on: [push, pull_request]\njobs:\n  work:\n    timeout-minutes: 15\n"
                             "    steps:\n      - run: echo ok\n        timeout-minutes: 99\n", Loader=yaml.BaseLoader)
        require_timeouts({"fixture.yml": workflow})
        self.assertEqual(sum(require_pr_budget({"fixture.yml": workflow}).values()), 1)

    def test_former_variants_matrix_is_24_jobs_despite_max_parallel(self):
        found = self.workflow({"variant": ["opt-1", "opt-2", "opt-3", "opt-4", "opt-5", "cflags-O0"],
                               "shard": ["0/4", "1/4", "2/4", "3/4"]})
        self.assertEqual(sum(pr_job_counts(found)[0].values()), 24)
        with self.assertRaisesRegex(ValueError, "PR job budget 24"):
            require_pr_budget(found)

    def test_boolean_filter_axis_does_not_hide_variant_cross_product(self):
        matrix = yaml.load("variant: [a, b, c, d, e, f]\nshard: [0, 1, 2, 3]\n"
                           "enabled: [true, false]\nexclude:\n  - enabled: false\n", Loader=yaml.BaseLoader)
        self.assertEqual(sum(pr_job_counts(self.workflow(matrix))[0].values()), 24)

    def test_include_only_matrix_and_partial_excludes(self):
        self.assertEqual(matrix_rows({"strategy": {"matrix": {"include": [{"os": "a"}, {"os": "b"}]}}},
                                     "pull_request"), [{"os": "a"}, {"os": "b"}])
        matrix = {"os": ["linux", "mac"], "python": ["3.12", "3.13"],
                  "exclude": [{"os": "mac"}],
                  "include": [{"mode": "release"}, {"os": "linux", "mode": "debug"},
                              {"os": "windows", "python": "3.13"}]}
        self.assertEqual(matrix_rows({"strategy": {"matrix": matrix}}, "pull_request"),
                         [{"os": "linux", "python": "3.12", "mode": "debug"},
                          {"os": "linux", "python": "3.13", "mode": "debug"},
                          {"os": "windows", "python": "3.13"}])

    def test_dynamic_axes_select_only_the_declared_event_branch(self):
        matrix = {"os": "${{ fromJSON(github.event_name == 'pull_request' && '[\"linux\"]' || '[\"linux\",\"mac\"]') }}",
                  "shard": ["0", "1"]}
        job = {"strategy": {"matrix": matrix}}
        self.assertEqual(len(matrix_rows(job, "pull_request")), 2)
        self.assertEqual(len(matrix_rows(job, "push")), 4)
        self.assertEqual(len(matrix_rows(job, "pull_request_target")), 4)

    def test_budget_sums_workflows_and_both_pr_event_types(self):
        found = self.workflow()
        found["target.yml"] = {"on": "pull_request_target", "jobs": {"metadata": {}}}
        self.assertEqual(sum(require_pr_budget(found).values()), 2)
        found["target.yml"]["on"] = list(PR_EVENTS)
        self.assertEqual(sum(require_pr_budget(found).values()), 3)
        found["fixture.yml"]["jobs"] = {f"job-{n}": {} for n in range(19)}
        with self.assertRaisesRegex(ValueError, "PR job budget 21"):
            require_pr_budget(found)

    def test_known_skips_count_one_check_unknown_conditions_count_every_row(self):
        for condition, count in (("github.event_name != 'pull_request'", 1), ("${{ false }}", 1),
                                 ("github.event.pull_request.head.repo.fork", 2)):
            with self.subTest(condition=condition):
                found = self.workflow({"worker": ["0", "1"]}, **{"if": condition})
                self.assertEqual(sum(require_pr_budget(found).values()), count)

    def test_no_more_than_two_shards_per_verification_group(self):
        found = self.workflow({"group": ["native-0", "native-1", "safety-0", "safety-1"]})
        found["fixture.yml"]["jobs"]["verification"] = found["fixture.yml"]["jobs"].pop("work")
        self.assertEqual(sum(require_pr_budget(found).values()), 4)
        matrix = found["fixture.yml"]["jobs"]["verification"]["strategy"]["matrix"]
        matrix["group"].append("native-2")
        with self.assertRaisesRegex(ValueError, "exceed their worker budget"):
            require_pr_budget(found)
        matrix["group"].pop()
        matrix["machine"] = ["x86_64", "aarch64"]
        with self.assertRaisesRegex(ValueError, "exceed their worker budget"):
            require_pr_budget(found)

    def test_other_matrices_cannot_exceed_two_workers(self):
        with self.assertRaisesRegex(ValueError, "exceed their worker budget"):
            require_pr_budget(self.workflow({"worker": ["0", "1", "2"]}))

    def test_only_ci_native_aot_can_use_four_workers(self):
        found = self.workflow({"group": [f"native-aot-{n}" for n in range(4)]})
        workflow = found.pop("fixture.yml")
        workflow["jobs"]["verification"] = workflow["jobs"].pop("work")
        found["ci.yml"] = workflow
        self.assertEqual(sum(require_pr_budget(found).values()), 4)
        matrix = workflow["jobs"]["verification"]["strategy"]["matrix"]
        matrix["group"].append("native-aot-4")
        with self.assertRaisesRegex(ValueError, "exceed their worker budget"):
            require_pr_budget(found)
        matrix["group"] = [f"hosted-{n}" for n in range(4)]
        with self.assertRaisesRegex(ValueError, "exceed their worker budget"):
            require_pr_budget(found)

    def test_twenty_pr_jobs_are_over_budget_even_without_matrices(self):
        found = self.workflow()
        found["fixture.yml"]["jobs"] = {f"job-{n}": {} for n in range(20)}
        with self.assertRaisesRegex(ValueError, "PR job budget 20 exceeds 19"):
            require_pr_budget(found)

    def test_unknown_dynamic_matrices_and_reusable_workflows_fail_closed(self):
        for matrix in ("${{ fromJSON(needs.plan.outputs.matrix) }}",
                       {"worker": "${{ fromJSON(inputs.workers) }}"},
                       {"enabled": ["${{ github.event_name == 'pull_request' }}"]},
                       {"worker": [{"count": "2"}]},
                       {"worker": ["0"], "exclude": [{"unknown": "yes"}]}, {}):
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                require_pr_budget(self.workflow(matrix))
        with self.assertRaisesRegex(ValueError, "reusable workflow"):
            require_pr_budget(self.workflow(uses="./.github/workflows/reusable.yml"))

    def test_missing_dynamic_and_long_timeouts_fail_including_releases(self):
        for minutes in (None, "", "0", "16", "25", "${{ inputs.minutes }}"):
            found = {"release.yml": {"on": {"push": {"tags": ["v*"]}},
                                     "jobs": {"publish": {"timeout-minutes": minutes}}}}
            with self.subTest(minutes=minutes), self.assertRaisesRegex(ValueError, "timeout-minutes"):
                require_timeouts(found)


class LimitTests(unittest.TestCase):
    def test_found(self):
        found = workflows()
        self.assertIn("ci.yml", found)
        self.assertIn("verification", found["ci.yml"]["jobs"])

    def test_every_job_has_a_timeout_of_at_most_fifteen_minutes(self):
        require_timeouts(workflows())

    def test_worst_case_pr_job_and_worker_budget(self):
        self.assertTrue(require_pr_budget(workflows()))

    def test_no_workflow_uses_pull_request_target(self):
        # Brownout runs of the trigger ended in startup_failure without running a job (#1190).
        found = workflows()
        self.assertIn("submissions.yml", found)
        self.assertEqual(sorted(name for name, workflow in found.items()
                                if "pull_request_target" in workflow.get("on", [])), [])

    def test_retired_dco_keeps_its_skipped_compatibility_check(self):
        workflow = workflows()["dco.yml"]
        self.assertEqual(workflow["on"], {"pull_request": {"types": ["opened", "synchronize", "reopened"]}})
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        self.assertEqual(list(workflow["jobs"]), ["dco"])
        job = workflow["jobs"]["dco"]
        self.assertEqual(job["name"], "DCO certified (fork pull requests)")
        self.assertEqual(selected_rows(job, job["if"], "pull_request"), [])
        self.assertEqual(require_pr_budget({"dco.yml": workflow}), {"dco.yml/pull_request/dco": 1})

    def test_gc_identity_and_jit_jobs_are_separate_only_in_full_verification(self):
        job = workflows()["ci.yml"]["jobs"]["verification"]
        groups = {f"gc-{kind}-{shard}" for kind in ("ir", "jit") for shard in (0, 1)}
        for event in ("push", "workflow_dispatch"):
            with self.subTest(event=event):
                selected = [(row["machine"], row["group"]) for row in matrix_rows(job, event)
                            if row["group"] in groups]
                self.assertCountEqual(selected, itertools.product(("x86_64", "aarch64"), groups))
        self.assertFalse(groups & {row["group"] for row in matrix_rows(job, "pull_request")})
        self.assertEqual(job["env"]["VERIFY_PROFILE"],
                         "${{ github.event_name == 'pull_request' && 'pr' || 'full' }}")

    def test_full_matrix_runs_every_declared_group_on_both_architectures(self):
        plan = subprocess.run(["tests/verify.sh", "--list"], cwd=ROOT,
                              env={**os.environ, "VERIFY_PROFILE": "full"},
                              check=True, capture_output=True, text=True, timeout=10).stdout
        groups = {line.split()[0] for line in plan.splitlines()} - {"all", "bootstrap"}
        # (but the back-out checks, which compare the hosted frontend's IR and state: x86-64 runs
        # them alone, and the aarch64 merge leaves them out, merge_verification.X86_ONLY_GROUPS)
        alone = {f"backout-{index}" for index in range(10)}
        self.assertLessEqual(alone, groups)
        job = workflows()["ci.yml"]["jobs"]["verification"]
        for event in ("push", "workflow_dispatch"):
            with self.subTest(event=event):
                self.assertCountEqual([(row["machine"], row["group"]) for row in matrix_rows(job, event)],
                                      [(machine, group) for machine, group in itertools.product(("x86_64", "aarch64"), groups)
                                       if machine == "x86_64" or group not in alone])
        pr_groups = {row["group"] for row in matrix_rows(job, "pull_request")}
        self.assertFalse({"python-free-3", "python-free-5", "ubsan-4", "ubsan-6", "gc-ir-3"} & pr_groups)

    def test_wasm_tool_calls_and_their_package_run_once_on_a_short_x86_row(self):
        # (a full run's in the qualification job's archive row, after the bootstrap it restores: in x86
        # native-2 they took the job past 15 minutes in main's run 52918030861, as in opt-off-0 and
        # native-0 before; a PR's in the second variants worker, after its configurations:
        # native-aot-0 took 786 s with them in PR run 52899681332)
        jobs = workflows()["ci.yml"]["jobs"]
        name = "Run Python tool calls through both Wasm backends"
        self.assertFalse([step for step in jobs["verification"]["steps"]
                          if step.get("name") in (name, "Upload the code mode package")])
        workers = [step for step in jobs["pr-variants"]["steps"] if step.get("name") == name]
        self.assertEqual([step["if"] for step in workers], ["matrix.worker == 1"])
        names = [step.get("name") for step in jobs["pr-variants"]["steps"]]
        self.assertLess(names.index("Sampled configurations on representative and changed cases"), names.index(name))
        qualification = jobs["qualification"]
        steps = {step.get("name"): step for step in qualification["steps"]}
        full, package = steps[name], steps["Upload the code mode package"]
        self.assertEqual((full["if"], package["if"]), ("matrix.task == 'archive'", "matrix.task == 'archive'"))
        self.assertEqual((full["run"], full["env"]), (workers[0]["run"], workers[0]["env"]))
        self.assertEqual(package["with"]["name"], "pystachy-npm")
        self.assertEqual(package["with"]["path"], "build/wasm/package")
        # (the archive row is x86-64 and full runs' alone, and restores the bootstrap before the step)
        self.assertEqual(qualification["runs-on"], "ubuntu-24.04")
        self.assertEqual(matrix_rows(qualification, "pull_request"), [{"task": "lean-ratchet-pr"}])
        self.assertIn({"task": "archive"}, matrix_rows(qualification, "push"))
        order = list(steps)
        self.assertLess(order.index("Restore the verified producer and its report"), order.index(name))
        self.assertLess(order.index(name), order.index("Upload the code mode package"))

    def test_full_qualification_does_not_block_bootstrap_consumers(self):
        jobs = workflows()["ci.yml"]["jobs"]
        bootstrap = jobs["bootstrap"]
        qualification = jobs["qualification"]
        self.assertEqual(matrix_rows(bootstrap, "pull_request"), [{"machine": "x86_64"}])
        self.assertEqual(matrix_rows(bootstrap, "push"), [{"machine": "x86_64"}, {"machine": "aarch64"}])
        # (a PR's one row, the row its skipped job showed, runs the Lean ratchet on its sample, after a
        # code bootstrap; full runs the archive and the corpus's six Lean ratchet shards)
        self.assertEqual(qualification["if"],
                         "github.event_name != 'pull_request' || needs.bootstrap.outputs.plan_x86_64 == 'code'")
        self.assertEqual(matrix_rows(qualification, "pull_request"), [{"task": "lean-ratchet-pr"}])
        self.assertEqual(matrix_rows(qualification, "push"),
                         [{"task": task} for task in ("archive", *(f"lean-ratchet-{n}" for n in range(6)))])
        self.assertEqual(qualification["needs"], "bootstrap")
        self.assertEqual(jobs["verification"]["needs"], "bootstrap")
        self.assertEqual(jobs["pr-variants"]["needs"], "bootstrap")
        for job in (bootstrap, jobs["verification"], jobs["pr-variants"]):
            self.assertFalse(any("check_bootstrap_tier.py" in step.get("run", "") for step in job["steps"]))
        commands = "\n".join(step.get("run", "") for step in qualification["steps"])
        for command in ("verification_bootstrap.py restore", "check_bootstrap_tier.py", "tools/release_smoke.py"):
            self.assertIn(command, commands)
        self.assertNotIn("continue-on-error", qualification)
        self.assertNotIn("pull_request", workflows()["performance.yml"]["on"])
        self.assertNotIn("distribution", jobs)

    def test_install_and_release_bootstrap_whole_at_the_default_tier_without_intel_macos(self):
        # Intel macOS left the release targets in v0.11.0 (#2019), and with it the reduced
        # first-stage tier and split Installation stages (#1767). Every platform now builds
        # the whole bootstrap in one job at the default tier.
        found = workflows()
        for filename, name, smoke in (("install.yml", "smoke", "tools/install_smoke.py"),
                                      ("release.yml", "binaries", "tools/release_smoke.py")):
            with self.subTest(workflow=filename):
                jobs = found[filename]["jobs"]
                job = jobs[name]
                self.assertEqual(job["timeout-minutes"], "15")
                self.assertEqual(job.get("needs"), "prepare" if filename == "release.yml" else None)
                self.assertNotIn("continue-on-error", job)
                self.assertNotIn("stage1", jobs)
                self.assertNotIn("stage2", jobs)
                text = (ROOT / ".github/workflows" / filename).read_text()
                for marker in ("macos-15-intel", "macos-x86_64", "BOOTSTRAP_AOT_OPT",
                               "BOOTSTRAP_STAGE1", "BOOTSTRAP_STAGE2"):
                    self.assertNotIn(marker, text)
                steps = [step for step in job["steps"] if "make" in step.get("run", "").splitlines()]
                self.assertEqual(len(steps), 1)
                self.assertNotIn("continue-on-error", steps[0])
                commands = "\n".join(step.get("run", "") for step in job["steps"])
                self.assertIn(smoke, commands)
                self.assertIn("make test-install", commands)

    def test_lint_overlaps_check_fast_lint_control_suites_and_queued_tasks_on_every_event(self):
        # The three longest suites start first; every other command queues behind them on the
        # runner's four CPUs, so Lint keeps headroom under 15 minutes (#1525).
        steps = workflows()["lint.yml"]["jobs"]["lint"]["steps"]
        controls = [step for step in steps if "test_*verif*.py" in step.get("run", "")]
        self.assertEqual(len(controls), 1)
        control = controls[0]
        self.assertNotIn("if", control)  # Includes docs-only PRs, main and manual runs.
        self.assertNotIn("continue-on-error", control)
        commands = "\n".join(step.get("run", "") for step in steps)
        for pattern in ("test_compiler_state*.py", "check-fast", "check-recordings"):
            self.assertEqual(commands.count(pattern), 1, pattern)
        # (the verification suite once, as two processes that together run each of its modules once)
        split = "test_*verif*.py=test_*verification*.py,test_verify_*.py"
        self.assertEqual(commands.count("test_*verif*.py"), 2)
        lines = control["run"].splitlines()
        self.assertEqual(lines[0], "python3 -m unittest discover -s tools -p test_lint_controls.py")
        self.assertEqual(lines[-2:], ["python3 tools/lint_controls.py --make 'check-fast lint' --jobs 4 "
                                      "\"${tasks[@]}\" \\",
                                      f"  --split '{split}' 'test_*verif*.py' 'test_compiler_state*.py'"])
        import lint_controls
        self.assertEqual(lint_controls.split_patterns("test_*verif*.py", split.split("=")[1].split(","),
                                                      ROOT / "tools"), split.split("=")[1].split(","))
        # Nothing runs after the queue, so no command escapes its overlap or its failure.
        self.assertIs(steps[-1], control)
        queued = lines[lines.index("done <<'TASKS'") + 1:lines.index("TASKS")]
        expected = [line for line in queued if line and not line.startswith("#")]
        self.assertEqual(expected[0], "make check-recordings")
        self.assertEqual(len(expected), len(set(expected)))
        # Run the step's own reader with a stand-in python3: each queued line is one --task.
        script = "python3() { printf '%s\\n' \"$@\"; }\n" + "\n".join(lines[1:]) + "\n"
        result = subprocess.run(["bash", "-e", "-c", script], capture_output=True, text=True,
                                check=True, timeout=10)
        self.assertEqual(result.stdout.splitlines(), [
            "tools/lint_controls.py", "--make", "check-fast lint", "--jobs", "4",
            *(arg for task in expected for arg in ("--task", task)),
            "--split", split, "test_*verif*.py", "test_compiler_state*.py",
        ])
        # check-fast's Lean boundary tests still require the checker that Lint built first.
        self.assertEqual(control["env"]["LEAN_BOUNDARY_REQUIRED"],
                         "${{ steps.lean-boundary.outputs.run != 'false' && '1' || '' }}")
        names = [step.get("name", "") for step in steps]
        self.assertLess(names.index("Build and audit the Lean boundary prototype"), steps.index(control))

    def test_generated_asan_runs_once_on_short_pr_worker_and_full_gc_jit(self):
        found = workflows()
        job = found["ci.yml"]["jobs"]["verification"]
        controls = [step for step in job["steps"] if "-p test_runtime_asan.py" in step.get("run", "")]
        self.assertEqual(len(controls), 1)
        control = controls[0]
        self.assertEqual(job["env"]["PYSTACHY_LLVM"], "/usr/lib/llvm-18/bin")
        self.assertEqual(control["run"].splitlines(), [
            "tools/setup.sh --sanitizer",
            "python3 -m unittest discover -s tools -p test_runtime_asan.py -v",
        ])
        # (full runs in gc-jit-0; a PR in the qualification job's row, after the restored bootstrap:
        # safety-1 took 670 s with it on representatives alone, PR run 52887671164)
        for event in ("pull_request", "push", "workflow_dispatch"):
            self.assertEqual(selected_rows(job, control["if"], event),
                             [] if event == "pull_request" else [{"machine": "x86_64", "group": "gc-jit-0"}])
        qualification = found["ci.yml"]["jobs"]["qualification"]
        pr = [step for step in qualification["steps"] if "-p test_runtime_asan.py" in step.get("run", "")]
        self.assertEqual([step["run"] for step in pr], [control["run"]])
        self.assertEqual(pr[0]["if"], "matrix.task == 'lean-ratchet-pr'")
        self.assertEqual(qualification["env"]["PYSTACHY_LLVM"], "/usr/lib/llvm-18/bin")
        names = [step.get("name") for step in qualification["steps"]]
        self.assertLess(names.index("Restore the verified producer and its report"), names.index(pr[0]["name"]))
        self.assertNotIn("continue-on-error", control)
        self.assertNotIn("continue-on-error", job)
        toolchains = [step for step in job["steps"] if "tools/setup.sh --minimal" in step.get("run", "")]
        self.assertEqual(len(toolchains), 1)
        self.assertLess(job["steps"].index(toolchains[0]), job["steps"].index(control))

    def test_runtime_controls_use_short_existing_workers_once_per_event(self):
        found = workflows()
        jobs = found["ci.yml"]["jobs"]
        lint_commands = "\n".join(step.get("run", "") for step in found["lint.yml"]["jobs"]["lint"]["steps"])
        self.assertNotIn("test_runtime_*.py", lint_commands)
        self.assertNotIn("check_cpu_buffers.sh", lint_commands)
        for event in ("pull_request", "push", "workflow_dispatch"):
            selected = []
            for name in ("verification", "pr-variants"):
                job = jobs[name]
                controls = [step for step in job["steps"] if "test_runtime_*.py" in step.get("run", "")]
                self.assertEqual(len(controls), 1, name)
                control = controls[0]
                self.assertNotIn("continue-on-error", control)
                self.assertNotIn("continue-on-error", job)
                self.assertEqual(job["env"]["PYSTACHY_LLVM"], "/usr/lib/llvm-18/bin")
                prior = "tests/verify.sh" if name == "verification" else "tools/pr_variants.py"
                worker = next(step for step in job["steps"] if prior in step.get("run", ""))
                self.assertLess(job["steps"].index(worker), job["steps"].index(control))
                job_condition = job["if"].split("&&")[0] if name == "pr-variants" else "True"
                for row in matrix_rows(job, event):
                    condition = "(" + job_condition + ") && (" + control["if"] + ")"
                    condition = condition.replace("github.event_name", repr(event))
                    for key in ("machine", "group"):
                        condition = condition.replace("matrix." + key, repr(row.get(key)))
                    condition = condition.replace("matrix.worker", str(row.get("worker")))
                    condition = condition.replace("&&", " and ").replace("||", " or ")
                    expression = ast.parse(condition, mode="eval")
                    allowed = (ast.Expression, ast.BoolOp, ast.Compare, ast.Constant, ast.And, ast.Or, ast.Eq, ast.NotEq)
                    self.assertTrue(all(isinstance(node, allowed) for node in ast.walk(expression)), condition)
                    if eval(compile(expression, "<runtime-controls condition>", "eval"), {"__builtins__": {}}, {}):
                        selected.append((name, row.get("machine"), row.get("group"), row.get("worker")))
            # (a PR's in the second variants worker, after its configurations: native-aot-0 took 671 s
            # with them on representatives alone, PR run 52887671164)
            expected = [("pr-variants", None, None, "1")] if event == "pull_request" else [
                ("verification", "x86_64", "gc-jit-0", None)]
            with self.subTest(event=event):
                self.assertEqual(selected, expected)

    def test_runtime_discovery_omits_only_asan_and_preserves_native_controls_and_failure(self):
        jobs = workflows()["ci.yml"]["jobs"]
        controls = [step for name in ("verification", "pr-variants") for step in jobs[name]["steps"]
                    if "test_runtime_*.py" in step.get("run", "")]
        self.assertEqual(len(controls), 2)
        lines = [[line for line in control["run"].splitlines() if not line.lstrip().startswith("#")]
                 for control in controls]
        self.assertEqual(lines[0], lines[1])
        lines = lines[0]
        lines = [line for line in controls[0]["run"].splitlines() if not line.lstrip().startswith("#")]
        self.assertEqual(lines, [
            "tools/setup.sh --sanitizer",
            'PYSTACHY_CACHE_TEST_LLVM="$PYSTACHY_LLVM" python3 tools/run_test_modules.py --jobs 4 \\',
            "  --exclude test_runtime_asan.py 'test_runtime_*.py'",
            'PY=python3 CC="$PYSTACHY_LLVM/clang" ASAN_OPTIONS=detect_leaks=1 \\',
            "  tools/check_cpu_buffers.sh '-fsanitize=address,undefined'",
            'PY=python3 CC="$PYSTACHY_LLVM/clang" ASAN_OPTIONS=detect_leaks=1 \\',
            "  tools/check_cpu_buffers.sh --negative-control '-fsanitize=address,undefined'",
        ])
        # The runner runs every module the pattern names but ASan's, each once, and fails when one
        # fails (a new module included); the real modules are what it would run.
        import run_test_modules
        names, empty = run_test_modules.modules(ROOT / "tools", ["test_runtime_*.py"], ["test_runtime_asan.py"])
        self.assertEqual(empty, [])
        self.assertEqual(names, sorted(path.name for path in (ROOT / "tools").glob("test_runtime_*.py")
                                       if path.name != "test_runtime_asan.py"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, body in (("test_runtime_a.py", "pass"), ("test_runtime_asan.py", "self.fail('asan')"),
                               ("test_runtime_added.py", "Path(__file__).with_suffix('.ran').write_text('')")):
                (root / name).write_text("from pathlib import Path\nimport unittest\n"
                                         f"class T(unittest.TestCase):\n    def test(self):\n        {body}\n")

            def run(*extra):
                return subprocess.run([sys.executable, str(ROOT / "tools/run_test_modules.py"), "--jobs", "4",
                                       "--start-dir", directory, *extra, "test_runtime_*.py"],
                                      capture_output=True, text=True, timeout=120)
            passed = run("--exclude", "test_runtime_asan.py")
            self.assertEqual(passed.returncode, 0, passed.stdout + passed.stderr)
            self.assertTrue((root / "test_runtime_added.ran").exists())
            self.assertIn("2 modules, 0 failed", passed.stdout)
            failed = run()   # (the failing module, here the one CI leaves out, fails the step)
            self.assertEqual(failed.returncode, 1, failed.stdout)
            self.assertIn("3 modules, 1 failed: test_runtime_asan.py", failed.stdout)
            (root / "test_runtime_a.py").write_text("raise ImportError('broken module')\n")
            broken = run("--exclude", "test_runtime_asan.py")
            self.assertEqual(broken.returncode, 1, broken.stdout)

    def test_runtime_setup_failures_stop_before_controls(self):
        found = workflows()
        steps = [step for workflow in ("ci.yml", "install.yml") for job in found[workflow]["jobs"].values()
                 for step in job["steps"] if step.get("run", "").startswith("tools/setup.sh --sanitizer\n")
                 or step.get("run") == "tools/setup.sh --sanitizer"]
        # Runtime controls in verification and pr-variants, generated ASan in verification and the
        # qualification job, and the netio smoke.
        self.assertEqual(len(steps), 5)
        for workflow in found.values():
            for job in workflow["jobs"].values():
                for step in job.get("steps", []):
                    self.assertNotIn("install -y libclang-rt-18-dev", step.get("run", ""))
        for step in steps:
            setup = step["run"].split("PYSTACHY_CACHE_TEST_LLVM=", 1)[0].split("python3 -m", 1)[0]
            self.assertEqual(setup.splitlines()[0], "tools/setup.sh --sanitizer")
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / "tools").mkdir()
                fake = root / "tools" / "setup.sh"
                fake.write_text('#!/bin/sh\nprintf "setup %s\\n" "$*" >> calls\nexit "$SETUP_STATUS"\n')
                fake.chmod(0o755)
                for status in (23, 0):
                    with self.subTest(step=step.get("name"), status=status):
                        (root / "calls").write_text("")
                        completed = subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c",
                                                    setup.rstrip("\n") + '\nprintf "controls\\n" >> calls\n'],
                                                   cwd=root, env=dict(os.environ, SETUP_STATUS=str(status)),
                                                   capture_output=True, text=True, timeout=10)
                        self.assertEqual(completed.returncode, status, completed.stderr)
                        expected = ["setup --sanitizer"] + ([] if status else ["controls"])
                        self.assertEqual((root / "calls").read_text().splitlines(), expected)

    @unittest.skipUnless(os.uname().sysname == "Linux", "tools/setup.sh uses apt on Linux")
    def test_setup_reaches_apt_only_for_missing_packages_of_its_mode(self):
        # Sanitizer groups must not wait on an apt mirror for BLAS packages or a runtime the image has.
        verification = workflows()["ci.yml"]["jobs"]["verification"]
        toolchain = next(step for step in verification["steps"] if step.get("name") == "LLVM 18 toolchain")
        self.assertIn("ubsan-[0-6]|safety-1) tools/setup.sh --sanitizer ;;", toolchain["run"])
        base = ["git", "make", "python3"]
        runtime = ["libclang-rt-18-dev"]
        blas = ["libblas3", "libopenblas0-pthread"]

        def apt(packages):
            return ["update", "install -y --no-install-recommends " + " ".join(packages)]
        cases = [
            ("--minimal", base, 0, []),
            ("--sanitizer", base + runtime, 0, []),
            ("--sanitizer", base, 0, apt(runtime)),
            ("--verify", base + runtime, 0, apt(blas)),
            ("--verify", base, 0, apt(runtime + blas)),
            ("--verify", base + runtime + blas, 0, []),
            ("--sanitizer", base, 1, ["update"] * 3),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fakes = {
                "dpkg-query": 'case " $INSTALLED " in *" $4 "*) printf "install ok installed" ;; *) exit 1 ;; esac\n',
                "apt-get": 'printf "%s\\n" "$*" >> "$APT_LOG"\n[ "$1" != update ] || [ -z "$APT_FAIL" ]\n',
                "sudo": 'exec "$@"\n',
                "sleep": "exit 0\n",
            }
            for tool in ("clang", "opt", "lli", "llvm-link", "llvm-as"):
                fakes[tool] = 'echo "LLVM version 18.1.3"\n'
            for name, body in fakes.items():
                (root / name).write_text("#!/bin/sh\n" + body)
                (root / name).chmod(0o755)
            log = root / "apt"
            for mode, installed, status, expected in cases:
                with self.subTest(mode=mode, installed=installed, status=status):
                    log.write_text("")
                    env = dict(os.environ, PATH=directory + os.pathsep + os.environ["PATH"], PYSTACHY_LLVM=directory,
                               INSTALLED=" ".join(installed), APT_LOG=str(log), APT_FAIL="1" if status else "")
                    completed = subprocess.run(["sh", str(ROOT / "tools" / "setup.sh"), mode], env=env,
                                               capture_output=True, text=True, timeout=30)
                    self.assertEqual(completed.returncode, status, completed.stderr)
                    self.assertEqual(log.read_text().splitlines(), expected)

    def test_pinned_typing_dependency_follows_full_widening_owner(self):
        job = workflows()["ci.yml"]["jobs"]["verification"]
        steps = job["steps"]
        installs = [step for step in steps if "/^typing_extensions==/p" in step.get("run", "")]
        self.assertEqual(len(installs), 1)
        install = installs[0]
        self.assertIn("tools/requirements-dev.txt", install["run"])
        self.assertNotIn("continue-on-error", install)
        verify = next(step for step in steps if step.get("name") == "Verify group")
        self.assertLess(steps.index(install), steps.index(verify))
        for event in ("pull_request", "push", "workflow_dispatch"):
            # (a PR's dynamic Any and promoting int checks run in native-aot-2, its widening in opt-in)
            expected = ([{"machine": "x86_64", "group": group} for group in ("opt-in", "native-aot-2")]
                        if event == "pull_request" else
                        [{"machine": machine, "group": group}
                         for machine in ("x86_64", "aarch64")
                         for group in ("runtime-cache", *(f"{family}-{index}"
                                                         for family in ("dynany-optin", "python-int-optin")
                                                         for index in range(3)))] +
                        [{"machine": "x86_64", "group": group} for group in ("gc-jit-1", "gc-ir-0", "gc-ir-1", "gc-ir-2", "gc-ir-3")])
            with self.subTest(event=event):
                self.assertCountEqual(selected_rows(job, install["if"], event), expected)

    def test_stack_size_controls_run_once_per_machine_on_short_rows(self):
        # (a PR's in the second variants worker; full runs' in gc-aot-2, 403 to 484 s on x86-64 without its
        # former pytest steps: scaling with them and the bounded Lean proofs took up to 863 s, and
        # dynany-optin-0 841 in run 52949927532)
        jobs = workflows()["ci.yml"]["jobs"]
        commands = ("test_runtime_thread.py", "test_stack_floor.py", "test_runtime_signatures.py")
        owners = {name: [step for step in job.get("steps", [])
                         if all(f"-p {command}" in step.get("run", "") for command in commands)]
                  for name, job in jobs.items()}
        self.assertEqual({name: len(steps) for name, steps in owners.items() if steps},
                         {"verification": 1, "pr-variants": 1})
        verification = owners["verification"][0]
        variants = owners["pr-variants"][0]
        for event in ("pull_request", "push", "workflow_dispatch"):
            with self.subTest(event=event):
                self.assertCountEqual(selected_rows(jobs["verification"], verification["if"], event),
                                      [] if event == "pull_request" else
                                      [{"machine": machine, "group": "gc-aot-2"} for machine in ("x86_64", "aarch64")])
        self.assertIn("matrix.worker == 1", variants["if"])
        self.assertNotIn("continue-on-error", verification)
        self.assertNotIn("continue-on-error", variants)

    def test_native_pytest_parity_runs_once_with_oracle_on_short_pr_worker(self):
        found = workflows()
        job = found["ci.yml"]["jobs"]["verification"]
        steps = job["steps"]
        probes = [step for step in steps if "make test-pytest-native" in step.get("run", "")]
        self.assertEqual(len(probes), 1)
        probe = probes[0]
        self.assertEqual(probe["run"], 'make test-pytest-native PYTEST_NATIVE_COMPILER="$PWD/build/verify/pystachy2"')
        self.assertEqual(probe["env"]["PYSTACHY_HOME"], "${{ github.workspace }}")
        self.assertNotIn("continue-on-error", probe)
        self.assertNotIn("continue-on-error", job)
        # (a PR's runner parity and shared examples in the qualification job's PR row: opt-in, which
        # ran both, reached 15 minutes in run 52868690662, and hosted 814 s with the parity in run
        # 52899681332. Full runs' parity beside the hosted IR oracle's second half, their examples in
        # gc-aot-0: gc-aot-2 with both took 675 to 847 s in x86-64 runs to 52929148566)
        for event in ("pull_request", "push", "workflow_dispatch"):
            with self.subTest(event=event):
                self.assertEqual(selected_rows(job, probe["if"], event),
                                 [] if event == "pull_request" else [{"machine": "x86_64", "group": "hosted-1"}])
        oracles = [step for step in steps if "/^pytest==/p" in step.get("run", "")]
        self.assertEqual(len(oracles), 1)
        workloads = [step for step in steps if "make test-pytest-workloads" in step.get("run", "")]
        self.assertEqual(len(workloads), 1)
        self.assertNotIn("continue-on-error", workloads[0])
        for event in ("pull_request", "push", "workflow_dispatch"):
            machines = ["x86_64"] if event == "pull_request" else ["x86_64", "aarch64"]
            self.assertCountEqual(selected_rows(job, workloads[0]["if"], event),
                                  [] if event == "pull_request" else
                                  [{"machine": machine, "group": "gc-aot-0"} for machine in machines])
            self.assertCountEqual(selected_rows(job, oracles[0]["if"], event),
                                  [{"machine": machine, "group": group} for machine in machines
                                   for group in (("benchmarks",) if event == "pull_request" else ("gc-aot-0", "benchmarks"))] +
                                  ([] if event == "pull_request" else [{"machine": "x86_64", "group": "hosted-1"}]))
        qualification = {step.get("name"): step for step in found["ci.yml"]["jobs"]["qualification"]["steps"]}
        pr_task = "matrix.task == 'lean-ratchet-pr'"
        for name, command in (("Workload pytest oracle dependency", "/^pytest==/p"),
                              ("Shared pytest example assertions", workloads[0]["run"]),
                              ("Generated native pytest runner parity", probe["run"]),
                              ("Adapted pyperformance benchmark correctness",
                               "make bench-pyperformance-check BENCH_COMPILER=build/verify/pystachy2")):
            with self.subTest(qualification=name):
                self.assertEqual(qualification[name]["if"], pr_task)
                self.assertIn(command, qualification[name]["run"])
                self.assertNotIn("continue-on-error", qualification[name])
        for name in ("Restore the verified producer and its report",):
            self.assertIn(pr_task, qualification[name]["if"])
        order = list(qualification)
        self.assertLess(order.index("Restore the verified producer and its report"),
                        order.index("Adapted pyperformance benchmark correctness"))
        self.assertLess(order.index("Workload pytest oracle dependency"), order.index("Shared pytest example assertions"))
        self.assertLess(order.index("Workload pytest oracle dependency"), order.index("Generated native pytest runner parity"))
        self.assertEqual(qualification["Generated native pytest runner parity"]["env"]["PYSTACHY_HOME"], "${{ github.workspace }}")
        self.assertLess(steps.index(oracles[0]), steps.index(workloads[0]))
        self.assertIn("tools/requirements-dev.txt", oracles[0]["run"])
        self.assertLess(steps.index(oracles[0]), steps.index(probe))
        self.assertNotIn("continue-on-error", oracles[0])
        lint_steps = found["lint.yml"]["jobs"]["lint"]["steps"]
        self.assertFalse(any("make test-pytest-native" in step.get("run", "") for step in lint_steps))
        reports = [step for step in steps if "build/pytest-controls.json" in step.get("with", {}).get("path", "")]
        self.assertEqual(len(reports), 1)
        self.assertEqual(reports[0]["if"], "always()")
        for path in ("build/pytest-native/examples.json", "build/pytest-native-aot/examples.json",
                     "build/pytest-controls.json", "build/pytest-upstream-bundled.json"):
            self.assertIn(path, reports[0]["with"]["path"].splitlines())

    def test_program_cache_probe_runs_once_per_machine_outside_compact_gc(self):
        # Full runs probe on both architectures' runtime-cache jobs; a pull request probes once, in
        # the first variants worker, after its configurations (native-aot-1 took 865 s with it on
        # representatives alone, PR run 52887671164).
        jobs = workflows()["ci.yml"]["jobs"]
        for event in ("pull_request", "push", "workflow_dispatch"):
            selected = []
            for name in ("verification", "pr-variants"):
                job = jobs[name]
                probes = [step for step in job["steps"] if "make test-program-cache " in step.get("run", "")]
                self.assertEqual(len(probes), 1, name)
                probe = probes[0]
                self.assertIn("PROGRAM_CACHE_COMPILER=build/verify/pystachy2", probe["run"])
                self.assertNotIn("continue-on-error", probe)
                self.assertEqual(probe["env"]["PYSTACHY_HOME"], "${{ github.workspace }}")
                # (the job's own condition: pr-variants' first test, which names the event; the
                # rest of it, and verification's, is the bootstrap's plan, the same for both)
                job_condition = job["if"].split("&&")[0] if name == "pr-variants" else "True"
                for row in matrix_rows(job, event):
                    # Evaluate only this condition's literal comparisons and boolean operators.
                    condition = "(" + job_condition + ") && (" + probe["if"] + ")"
                    condition = condition.replace("github.event_name", repr(event))
                    condition = condition.replace("matrix.group", repr(row.get("group")))
                    condition = condition.replace("matrix.worker", str(row.get("worker")))  # (a number)
                    condition = condition.replace("&&", " and ").replace("||", " or ")
                    expression = ast.parse(condition, mode="eval")
                    allowed = (ast.Expression, ast.BoolOp, ast.Compare, ast.Constant, ast.And, ast.Or, ast.Eq)
                    self.assertTrue(all(isinstance(node, allowed) for node in ast.walk(expression)), condition)
                    if eval(compile(expression, "<program-cache condition>", "eval"), {"__builtins__": {}}, {}):
                        selected.append((name, row.get("machine"), row.get("group"), row.get("worker")))
            expected = [("pr-variants", None, None, "0")] if event == "pull_request" else [
                ("verification", "x86_64", "runtime-cache", None), ("verification", "aarch64", "runtime-cache", None)]
            with self.subTest(event=event):
                self.assertCountEqual(selected, expected)
            for name in ("verification", "pr-variants"):
                uploads = [step for step in jobs[name]["steps"] if step.get("uses", "").startswith("actions/upload-artifact")
                           and "build/program-cache-checks.json" in step["with"]["path"]]
                self.assertEqual(len(uploads), 1, name)


if __name__ == "__main__":
    unittest.main()
