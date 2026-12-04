#!/usr/bin/env python3
"""Bounded native ARM64 qualification for code PRs, independently checked by Verification."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time
import unittest

import ci_sample
import python_int_gate
import verification_bootstrap as bundle

ROOT = Path(__file__).resolve().parents[1]
PROFILE = "pr-arm64"
STEPS = ("native", "gc", "python-int", "python-int-gc", "runtime-abi", "runtime-table")
# The common sample already covers every corpus area and all changed cases. Keep
# these representation boundaries even when cheaper representatives are selected.
ARM_CASES = (
    "tests/programs/strings/str_dict_hash.py",
    "tests/programs/numbers/python_int_arith.py",
    "tests/programs/numbers/python_int_any_dict_mixed.py",
    "tests/programs/numbers/float_rounding_paths.py",
    "tests/programs/inference/dynany_math_rounding.py",
    "tests/programs/inference/dynany_math_rounding_promote.py",
    "tests/programs/upstream/upstream_math_fma.py",
    "tests/programs/runtime/rt_list_vacated.py",
)
# This regression depends on the promoting-int frame layout on ARM. Merely
# selecting its unchanged source above never exercises that configuration.
PYTHON_INT_CASES = ("tests/programs/runtime/rt_list_vacated.py",)


def selection(root, base):
    if not base:
        raise ValueError("ARM qualification requires the validated PR base")
    selected = ci_sample.manifest(root, base)
    for name in ARM_CASES:
        if not (root / name).is_file():
            raise ValueError(f"missing ARM boundary case: {name}")
    cases = sorted(set(selected["cases"]) | set(ARM_CASES))
    selected.update(profile=PROFILE, selector="arm-boundaries-v1/" + selected["selector"], cases=cases,
                    cases_sha256=bundle.digest(("\n".join(cases) + "\n").encode()))
    return selected


def environment(root):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("PYSTACHY_") and key not in ("VERIFY_BOOTSTRAP_DIR", "VERIFY_PROFILE")}
    env.update(PYSTACHY_HOME=str(root), PYSTACHY_JOBS="4", VERIFY_PROFILE="full")
    if "PYSTACHY_LLVM" in os.environ:
        env["PYSTACHY_LLVM"] = os.environ["PYSTACHY_LLVM"]
    return env


def compiler_machine(data):
    # Require a little-endian ELF64 AArch64 executable, not merely an ARM label
    # on a report or an x86 bootstrap downloaded from another job.
    if len(data) < 20 or data[:6] != b"\x7fELF\x02\x01" or int.from_bytes(data[18:20], "little") != 183:
        raise ValueError("ARM qualification needs a native AArch64 ELF compiler")
    return "aarch64"


def abi_suite(root):
    return unittest.defaultTestLoader.discover(str(root / "tools"), pattern="test_runtime_abi.py")


def abi_controls(root=ROOT):
    suite = abi_suite(root)
    expected = suite.countTestCases()
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    record = {"expected": expected, "passed": result.testsRun - len(result.failures) - len(result.errors),
              "failed": len(result.failures) + len(result.errors), "skipped": len(result.skipped)}
    print(json.dumps(record, sort_keys=True))
    return 0 if expected and result.wasSuccessful() and not result.skipped else 1


def validate_python_int(report, compiler_sha256, gc_stress, root=ROOT):
    python_int_gate.validate_report(report, root, expected_cases=list(PYTHON_INT_CASES),
                                    expected_gc_stress=gc_stress)
    if (report.get("compiler_sha256") != compiler_sha256 or report.get("shard_index") != 0 or
            report.get("shard_count") != 1 or report.get("native_suite") is not False or
            report.get("expected_failures") != 0 or report.get("native_ir_checks") != 0):
        raise ValueError("ARM promoting-int checks need their own bootstrap with no exemptions or deferrals")


def validate(report, root=ROOT, base=None):
    if not isinstance(report, dict) or report.get("schema") != 1 or report.get("profile") != PROFILE:
        raise ValueError("missing ARM qualification report")
    if report.get("result") != "pass":
        raise ValueError("ARM qualification did not pass")
    manifest = report.get("bootstrap_manifest", {})
    identity = manifest.get("identity", {})
    if identity.get("system") != "Linux" or identity.get("machine") != "aarch64":
        raise ValueError("ARM report needs native Linux aarch64 evidence")
    for key, value in bundle.source_identity(root).items():
        if identity.get(key) != value:
            raise ValueError(f"ARM source identity differs: {key}")
    if identity.get("github_run_id") != os.environ.get("GITHUB_RUN_ID", ""):
        raise ValueError("ARM evidence belongs to another workflow run")
    if (identity.get("python_implementation") != "cpython" or
            identity.get("python_version") != (root / ".python-version").read_text().strip()):
        raise ValueError("ARM evidence needs the pinned CPython")
    producer = report.get("bootstrap", {})
    bundle.validate_producer(producer, identity, root)
    bootstrap = producer["steps"][0]
    hashes = manifest.get("sha256", {})
    if (manifest.get("schema") != 1 or set(hashes) != {*bundle.PAYLOAD, "verification.json"} or
            any(not re.fullmatch(r"[0-9a-f]{64}", str(value)) for value in hashes.values()) or
            bundle.digest(bundle.canonical(manifest)) != bootstrap.get("bootstrap_bundle_id") or
            hashes.get("stage1.ll") != bootstrap.get("ir_sha256") or
            hashes.get("rt1.ll") != bootstrap.get("runtime_ir_sha256") or
            hashes.get("rt2.ll") != hashes.get("rt1.ll") or
            bootstrap.get("runtime_ir_identical") is not True or
            bootstrap.get("bootstrap_reused") is not False):
        raise ValueError("ARM bootstrap fixed-point evidence is incomplete")
    if report.get("compiler") != {"machine": "aarch64", "sha256": hashes["pystachy2"]}:
        raise ValueError("ARM compiler identity differs from its own bootstrap")
    selected = selection(root, base)
    if report.get("selection") != selected:
        raise ValueError("ARM case selection differs from the current tree and PR base")
    steps = report.get("steps", [])
    if [step.get("name") for step in steps] != list(STEPS):
        raise ValueError("ARM qualification is missing required steps")
    expected = ci_sample.expected_checks(selected["cases"], root=root)
    for step in steps:
        if step.get("result") != "pass":
            raise ValueError(f"ARM step failed: {step['name']}")
        if step["name"] in ("native", "gc"):
            interval = 1 if step["name"] == "gc" else 0
            wanted = {"passed": expected, "failed": 0, "expected": expected,
                      "modes": ["jit", "aot"], "program_gc_interval": interval}
            if any(step.get(key) != value for key, value in wanted.items()):
                raise ValueError(f"ARM {step['name']} has incomplete native coverage")
        elif step["name"] in ("python-int", "python-int-gc"):
            validate_python_int(step.get("python_int"), hashes["pystachy2"],
                                step["name"] == "python-int-gc", root)
        elif step["name"] == "runtime-abi":
            count = abi_suite(root).countTestCases()
            if not count or any(step.get(key) != value for key, value in
                                {"passed": count, "failed": 0, "expected": count, "skipped": 0}.items()):
                raise ValueError("ARM runtime ABI controls failed or skipped")
        elif not all(isinstance(step.get(key), int) and step[key] > 0
                     for key in ("entries", "exception_classes")):
            raise ValueError("ARM runtime declaration evidence is missing")


def qualify(root=ROOT, base=None):
    output = root / "build/pr-arm"
    output.mkdir(parents=True, exist_ok=True)
    report = {"schema": 1, "profile": PROFILE, "result": "fail", "steps": []}
    # Leave four minutes of the existing 15-minute job ceiling for setup/uploads.
    deadline = time.monotonic() + 660
    env = environment(root)

    def run(name, command, overrides=None):
        with (output / (name + ".log")).open("w") as log:
            remaining = max(1, deadline - time.monotonic())
            # timeout signals the whole owned process group, including compiler/test
            # children, before the outer wait can expire and leave them behind.
            subprocess.run(["timeout", "--kill-after=10s", str(remaining), *command],
                           cwd=root, env={**env, **(overrides or {})},
                           stdout=log, stderr=subprocess.STDOUT, check=True,
                           timeout=remaining + 15)
        return (output / (name + ".log")).read_text()

    try:
        if platform.system() != "Linux" or platform.machine() != "aarch64":
            raise ValueError("ARM qualification must run on native Linux aarch64")
        if platform.python_version() != (root / ".python-version").read_text().strip():
            raise ValueError("ARM qualification requires the pinned Python version")
        report["selection"] = selection(root, base)
        before = bundle.identity(root)
        with tempfile.TemporaryDirectory(prefix="private-", dir=output) as temporary:
            env["PYSTACHY_CACHE"] = str(Path(temporary) / "cache")
            run("bootstrap", ["sh", "tests/verify.sh", "bootstrap"], {"PY": sys.executable})
            directory = Path(temporary) / "bootstrap"
            bundle.export_bundle(directory, root)
            report["bootstrap_manifest"] = bundle.read_json(bundle.read_file(directory / "manifest.json"))
            report["bootstrap"] = bundle.read_json(bundle.read_file(root / "build/verification.json"))
            compiler = root / "build/verify/pystachy2"
            data = bundle.read_file(compiler)
            report["compiler"] = {"machine": compiler_machine(data), "sha256": bundle.digest(data)}
            expected = ci_sample.expected_checks(report["selection"]["cases"], root=root)
            for name in ("native", "gc"):
                interval = 1 if name == "gc" else 0
                log = run(name, ["sh", "tests/run.sh", str(compiler), "jit aot", *report["selection"]["cases"]],
                          {"PYSTACHY_IRCHECK": "1", "PYSTACHY_GC_STRESS_PROGRAM": str(interval)})
                if not re.search(rf"(?m)^{expected} passed, 0 failed\n?\Z", log):
                    raise ValueError(f"ARM {name} did not run every expected check")
                report["steps"].append({"name": name, "result": "pass", "expected": expected,
                                        "passed": expected, "failed": 0, "modes": ["jit", "aot"],
                                        "program_gc_interval": interval})
            for name in ("python-int", "python-int-gc"):
                gc_stress = name == "python-int-gc"
                path = output / (name + ".json")
                path.unlink(missing_ok=True)
                command = [sys.executable, "tools/python_int_gate.py", "--compiler", str(compiler),
                           "--modes", "jit", "aot", "--jobs", "1", "--report", str(path)]
                if gc_stress:
                    command.append("--gc-stress")
                run(name, [*command, "--cases", *PYTHON_INT_CASES])
                evidence = bundle.read_json(bundle.read_file(path))
                validate_python_int(evidence, report["compiler"]["sha256"], gc_stress, root)
                report["steps"].append({"name": name, "result": "pass", "python_int": evidence})
            log = run("runtime-abi", [sys.executable, "tools/pr_arm_verification.py", "abi-controls"])
            report["steps"].append({"name": "runtime-abi", "result": "pass", **json.loads(log.splitlines()[-1])})
            log = run("runtime-table", [sys.executable, "tools/check_runtime.py"])
            match = re.search(r"(?m)^(\d+) RUNTIME entries, (\d+) exception classes:", log)
            if not match:
                raise ValueError("ARM runtime declaration check produced no evidence")
            report["steps"].append({"name": "runtime-table", "result": "pass",
                                    "entries": int(match[1]), "exception_classes": int(match[2])})
        if bundle.identity(root) != before or report["bootstrap_manifest"]["identity"] != before:
            raise ValueError("ARM checkout or toolchain changed during qualification")
        report["result"] = "pass"
        validate(report, root, base)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        report.update(result="fail", error=str(error))
        raise
    finally:
        bundle.write_file(output / "report.json", bundle.canonical(report) + b"\n")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "check", "abi-controls"))
    parser.add_argument("report", nargs="?", type=Path)
    parser.add_argument("--base", default=os.environ.get("CI_BASE_SHA"))
    args = parser.parse_args(argv)
    try:
        if args.action == "abi-controls":
            return abi_controls()
        if args.action == "run":
            qualify(base=args.base)
        else:
            if args.report is None:
                raise ValueError("checking ARM evidence requires a report file")
            validate(bundle.read_json(bundle.read_file(args.report)), base=args.base)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(f"ARM qualification: {error}", file=sys.stderr)
        return 1
    print("ARM qualification passed (bounded PR evidence)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
