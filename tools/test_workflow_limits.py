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
import tempfile
import unittest
from unittest.mock import patch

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
        alone = {f"backout-{index}" for index in range(8)}
        self.assertLessEqual(alone, groups)
        job = workflows()["ci.yml"]["jobs"]["verification"]
        for event in ("push", "workflow_dispatch"):
            with self.subTest(event=event):
                self.assertCountEqual([(row["machine"], row["group"]) for row in matrix_rows(job, event)],
                                      [(machine, group) for machine, group in itertools.product(("x86_64", "aarch64"), groups)
                                       if machine == "x86_64" or group not in alone])
        pr_groups = {row["group"] for row in matrix_rows(job, "pull_request")}
        self.assertFalse({"python-free-3", "ubsan-4"} & pr_groups)

    def test_full_qualification_does_not_block_bootstrap_consumers(self):
        jobs = workflows()["ci.yml"]["jobs"]
        bootstrap = jobs["bootstrap"]
        qualification = jobs["qualification"]
        self.assertEqual(matrix_rows(bootstrap, "pull_request"), [{"machine": "x86_64"}])
        self.assertEqual(matrix_rows(bootstrap, "push"), [{"machine": "x86_64"}, {"machine": "aarch64"}])
        self.assertEqual(qualification["if"],
                         "github.event_name != 'pull_request' || needs.bootstrap.outputs.plan_x86_64 == 'code'")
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

    def test_only_intel_macos_selects_the_qualified_temporary_bootstrap_tier(self):
        found = workflows()
        for filename, name, smoke in (("install.yml", "smoke", "tools/install_smoke.py"),
                                      ("release.yml", "binaries", "tools/release_smoke.py")):
            with self.subTest(workflow=filename):
                job = found[filename]["jobs"][name]
                self.assertEqual(job["timeout-minutes"], "15")
                if filename == "install.yml":
                    # The Intel first and second stages run in their own jobs (#1767); the smoke
                    # job finishes that bootstrap and builds the others whole at the default tier.
                    jobs = found[filename]["jobs"]
                    stage1, stage2 = jobs["stage1"], jobs["stage2"]
                    for stage in (stage1, stage2):
                        self.assertEqual(stage["runs-on"], "macos-15-intel")
                        self.assertEqual(stage["timeout-minutes"], "15")
                        self.assertNotIn("continue-on-error", stage)
                    self.assertEqual(stage2["needs"], "stage1")
                    self.assertEqual(job["needs"], "stage2")
                    first = [step for step in stage1["steps"] if "BOOTSTRAP_AOT_OPT" in step.get("env", {})]
                    self.assertEqual(len(first), 1)
                    self.assertEqual(first[0]["env"]["BOOTSTRAP_AOT_OPT"], "0")
                    self.assertIn("make stage1", first[0]["run"].splitlines())
                    second = [step for step in stage2["steps"] if "BOOTSTRAP_STAGE1" in step.get("env", {})]
                    self.assertEqual(len(second), 1)
                    self.assertEqual(second[0]["env"], {"BOOTSTRAP_STAGE1": "reuse"})
                    self.assertIn("make stage2", second[0]["run"].splitlines())
                    for stage in (stage2, job):
                        self.assertFalse([step for step in stage["steps"]
                                          if "BOOTSTRAP_AOT_OPT" in step.get("env", {})])
                    steps = [step for step in job["steps"] if "BOOTSTRAP_STAGE1" in step.get("env", {})]
                    self.assertEqual(len(steps), 1)
                    for variable in ("BOOTSTRAP_STAGE1", "BOOTSTRAP_STAGE2"):
                        self.assertEqual(steps[0]["env"][variable],
                                         "${{ matrix.os == 'macos-15-intel' && 'reuse' || '' }}")
                else:
                    steps = [step for step in job["steps"] if "BOOTSTRAP_AOT_OPT" in step.get("env", {})]
                    self.assertEqual(len(steps), 1)
                    self.assertEqual(steps[0]["env"]["BOOTSTRAP_AOT_OPT"],
                                     "${{ matrix.os == 'macos-15-intel' && '0' || '2' }}")
                bootstrap = steps[0]
                self.assertIn("make", bootstrap["run"].splitlines())
                self.assertNotIn("continue-on-error", bootstrap)
                self.assertNotIn("continue-on-error", job)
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
        for pattern in ("test_*verif*.py", "test_compiler_state*.py", "check-fast", "check-recordings"):
            self.assertEqual(commands.count(pattern), 1, pattern)
        lines = control["run"].splitlines()
        self.assertEqual(lines[0], "python3 -m unittest discover -s tools -p test_lint_controls.py")
        self.assertEqual(lines[-1], "python3 tools/lint_controls.py --make 'check-fast lint' --jobs 4 "
                                    "\"${tasks[@]}\" 'test_*verif*.py' 'test_compiler_state*.py'")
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
            "test_*verif*.py", "test_compiler_state*.py",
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
        for event in ("pull_request", "push", "workflow_dispatch"):
            group = "safety-1" if event == "pull_request" else "gc-jit-0"
            self.assertEqual(selected_rows(job, control["if"], event),
                             [{"machine": "x86_64", "group": group}])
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
                    allowed = (ast.Expression, ast.BoolOp, ast.Compare, ast.Constant, ast.And, ast.Or, ast.Eq)
                    self.assertTrue(all(isinstance(node, allowed) for node in ast.walk(expression)), condition)
                    if eval(compile(expression, "<runtime-controls condition>", "eval"), {"__builtins__": {}}, {}):
                        selected.append((name, row.get("machine"), row.get("group"), row.get("worker")))
            expected = [("pr-variants", None, None, "1")] if event == "pull_request" else [
                ("verification", "x86_64", "gc-jit-0", None)]
            with self.subTest(event=event):
                self.assertEqual(selected, expected)

    def test_runtime_discovery_omits_only_asan_and_preserves_native_controls_and_failure(self):
        jobs = workflows()["ci.yml"]["jobs"]
        controls = [step for name in ("verification", "pr-variants") for step in jobs[name]["steps"]
                    if "test_runtime_*.py" in step.get("run", "")]
        self.assertEqual(len(controls), 2)
        self.assertEqual(controls[0]["run"], controls[1]["run"])
        command = controls[0]["run"]
        self.assertTrue(command.startswith("tools/setup.sh --sanitizer\n"))
        self.assertIn('PYSTACHY_CACHE_TEST_LLVM="$PYSTACHY_LLVM" python3 -', command)
        self.assertIn("<<'PY'\n", command)
        script, native = command.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)
        self.assertEqual(native.splitlines(), [
            'PY=python3 CC="$PYSTACHY_LLVM/clang" ASAN_OPTIONS=detect_leaks=1 \\',
            "  tools/check_cpu_buffers.sh '-fsanitize=address,undefined'",
            'PY=python3 CC="$PYSTACHY_LLVM/clang" ASAN_OPTIONS=detect_leaks=1 \\',
            "  tools/check_cpu_buffers.sh --negative-control '-fsanitize=address,undefined'",
        ])
        paths = [*sorted((ROOT / "tools").glob("test_runtime_*.py")), Path("test_runtime_added.py")]
        self.assertIn("test_runtime_asan.py", [path.name for path in paths])
        expected = [path.name for path in paths if path.name != "test_runtime_asan.py"]
        for success in (True, False):
            with self.subTest(success=success), patch.object(Path, "glob", return_value=iter(paths)), \
                    patch.object(unittest.defaultTestLoader, "discover", return_value=unittest.TestSuite()) as discover, \
                    patch.object(unittest, "TextTestRunner") as runner:
                runner.return_value.run.return_value.wasSuccessful.return_value = success
                with self.assertRaises(SystemExit) as raised:
                    exec(compile(script, "<CI runtime discovery>", "exec"), {})
                self.assertEqual(raised.exception.code, not success)
                self.assertCountEqual(discover.call_args_list,
                                      [unittest.mock.call("tools", pattern=name) for name in expected])

    def test_runtime_setup_failures_stop_before_controls(self):
        found = workflows()
        steps = [step for workflow in ("ci.yml", "install.yml") for job in found[workflow]["jobs"].values()
                 for step in job["steps"] if step.get("run", "").startswith("tools/setup.sh --sanitizer\n")
                 or step.get("run") == "tools/setup.sh --sanitizer"]
        # Runtime controls in verification and pr-variants, generated ASan, and the netio smoke.
        self.assertEqual(len(steps), 4)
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
        self.assertIn("ubsan-[0-4]|safety-1) tools/setup.sh --sanitizer ;;", toolchain["run"])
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
            expected = ([{"machine": "x86_64", "group": "opt-in"}] if event == "pull_request" else
                        [{"machine": machine, "group": group}
                         for machine in ("x86_64", "aarch64")
                         for group in ("runtime-cache", *(f"{family}-{index}"
                                                         for family in ("dynany-optin", "python-int-optin")
                                                         for index in range(3)))] +
                        [{"machine": "x86_64", "group": "gc-jit-1"}])
            with self.subTest(event=event):
                self.assertCountEqual(selected_rows(job, install["if"], event), expected)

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
        for event in ("pull_request", "push", "workflow_dispatch"):
            with self.subTest(event=event):
                group = "opt-in" if event == "pull_request" else "gc-aot-2"
                self.assertEqual(selected_rows(job, probe["if"], event),
                                 [{"machine": "x86_64", "group": group}])
        oracles = [step for step in steps if "/^pytest==/p" in step.get("run", "")]
        self.assertEqual(len(oracles), 1)
        workloads = [step for step in steps if "make test-pytest-workloads" in step.get("run", "")]
        self.assertEqual(len(workloads), 1)
        self.assertNotIn("continue-on-error", workloads[0])
        for event in ("pull_request", "push", "workflow_dispatch"):
            machines = ["x86_64"] if event == "pull_request" else ["x86_64", "aarch64"]
            group = "opt-in" if event == "pull_request" else "gc-aot-2"
            self.assertCountEqual(selected_rows(job, workloads[0]["if"], event),
                                  [{"machine": machine, "group": group} for machine in machines])
            self.assertCountEqual(selected_rows(job, oracles[0]["if"], event),
                                  [{"machine": machine, "group": owner}
                                   for machine in machines for owner in (group, "benchmarks")])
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
        # Full runs probe on both architectures' runtime-cache jobs; a pull request probes once,
        # in the first native JIT worker, outside the contracts and compact cache/GC jobs.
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
            uploads = [step for step in jobs["pr-variants"]["steps"] if step.get("uses", "").startswith("actions/upload-artifact")
                       and "build/program-cache-checks.json" in step["with"]["path"]]
            self.assertEqual(len(uploads), 1)


if __name__ == "__main__":
    unittest.main()
