#!/usr/bin/env python3
"""Fail closed when assembling the parallel CI jobs' verification reports."""
import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

import annotation_widening
import check_example_cli
import dynany_optin
import python_int_gate

ROOT = Path(__file__).resolve().parent.parent
SUITE_STEPS = {"tests-cpython", "tests-native-0", "tests-native-1", "tests-native-2",
               "tests-opt-off-0", "tests-opt-off-1", "tests-opt-off-2", "runtime-cache", "python-free-0",
               "python-free-1", "python-free-2", "python-free-3", "python-free-4", "python-free-5", "ubsan-0",
               "ubsan-1", "ubsan-2", "ubsan-3", "ubsan-4", "ubsan-5", "ubsan-6", "gc-jit-0", "gc-jit-1", "gc-aot-0",
               "gc-aot-1", "gc-aot-2"}
# Steps that run one of the disjoint shards of the corpus (tests/verify.sh shard_cases), and how many
# shards their suite has: the name ends in the shard index.
SHARDED_STEPS = {f"{suite}-{index}": count for suite, count in
                 (("tests-native", 3), ("tests-opt-off", 3), ("python-free", 6),
                  ("ubsan", 7), ("gc-ir", 4), ("gc-jit", 2), ("gc-aot", 3))
                 for index in range(count)}
# The PR profile keeps full native coverage in four JIT and four AOT quarters. Each alternate configuration runs
# the common deterministic sample in one worker; these are not partial shards of the full gate.
PR_NATIVE_SHARDS = {"jit": 4, "aot": 4}
PR_NATIVE_STEPS = {f"tests-native-{mode}-{index}": mode for mode, count in PR_NATIVE_SHARDS.items()
                   for index in range(count)}
SUITE_STEPS.update(PR_NATIVE_STEPS)
PR_SHARDED_STEPS = {**{name: PR_NATIVE_SHARDS[mode] for name, mode in PR_NATIVE_STEPS.items()}, "tests-opt-off-0": 1,
                    "python-free-0": 1, "ubsan-0": 1, "gc-jit-0": 1, "gc-aot-0": 1}
# The GC suites run their shards (halves in JIT, thirds in AOT) with program stress alone, compiled by
# stage 2 unstressed, after the gc-ir quarters have shown the stage-2 compiler collecting every
# GC_COMPILER_INTERVAL allocations to compile every case to the same IR, messages and status. Each
# runs a sample of its shard end to end with the compiler stressed too, first: the cases at positions
# GC_SAMPLE_OFFSETS[mode] modulo GC_SAMPLE_EVERY of the shard as shard_cases lists it (tests/verify.sh)
GC_STEPS = {"gc-jit-0", "gc-jit-1", "gc-aot-0", "gc-aot-1", "gc-aot-2"}
GC_IR_STEPS = ("gc-ir-0", "gc-ir-1", "gc-ir-2", "gc-ir-3")
GC_COMPILER_INTERVAL = 1000
GC_SAMPLE_EVERY = 16
GC_SAMPLE_OFFSETS = {"jit": 4, "aot": 12}
# The halves of tools/scaling.py's check (tests/verify.sh's SCALING_0 and the shapes it leaves)
SCALING_STEPS = ("scaling-0", "scaling-1")
# The opt-in sweeps' shards (tests/verify.sh's dynany-optin-I and python-int-optin-I groups)
DYNANY_SHARDS = 3
PYTHON_INT_SHARDS = 3
# tests-cpython runs one case in HOSTED_SAMPLE_OF end to end (tests/verify.sh's sample_cases: those at
# positions 0 modulo HOSTED_SAMPLE_OF of the corpus in C order); it compares every case's IR, messages
# and exit status with stage 2's
HOSTED_SAMPLE_OF = 64
# tests-cpython compares the IR of shard 0 of HOSTED_IR_SHARDS (the cases at positions 0 modulo it of the
# corpus in C order) and tests-cpython-1 that of shard 1, so that together they compare every case
HOSTED_IR_SHARDS = 2


# The backout-I groups (tests/verify.sh) run tools/compiler_state_backout.py --all on the cases at
# positions I modulo BACKOUT_SHARDS of the corpus in C order: in each mode of BACKOUT_MODES, every
# case must compile the same. The tool is hosted and compares frontend IR, messages, status and state,
# which no target changes (the compiler's PLATFORM is the system, and both are little-endian Linux):
# the groups run on x86-64 alone, and an aarch64 merge requires the rest (X86_ONLY_GROUPS). A PR runs
# backout-0 and backout-1 on the halves of the PR sample, which hold the PR's new and changed cases, so
# that state a change adds to the compiler is taken back with the rest before it merges. Each step also
# runs tools/inference_restarts.py --oracle on its cases: every case that restarts must compile once
# from the facts its last attempt compiled with to the same IR, or be rejected so with the same
# messages, its IR checked; a whole shard of the corpus holds some that restart. A PR runs backout-0 and
# backout-1 on the PR sample's halves (the cases at positions I modulo PR_BACKOUT_SHARDS of it)
BACKOUT_SHARDS = 10
PR_BACKOUT_SHARDS = 2
BACKOUT_STEPS = tuple(f"backout-{index}" for index in range(BACKOUT_SHARDS))
BACKOUT_MODES = ("bodies", "admit", "decl")
X86_ONLY_GROUPS = frozenset(BACKOUT_STEPS)


def backout_cases(corpus_cases, index):
    """How many of CORPUS_CASES cases shard INDEX of BACKOUT_SHARDS holds (tests/verify.sh's sample_cases)."""
    return len(range(index, corpus_cases, BACKOUT_SHARDS))


def validate_backout_step(step, sources, label, selection=None):
    """A backout-I step checked its whole shard, in every mode, and found every case the same.

    With a PR's SELECTION, backout-I checked half I of the PR sample (tests/verify.sh's pr-cases.log,
    which holds the PR's new and changed cases): the cases at positions I modulo PR_BACKOUT_SHARDS
    of it, in their order."""
    index = BACKOUT_STEPS.index(step["name"])
    if selection is None:
        shards = BACKOUT_SHARDS
        cases = backout_cases(integer(sources.get("corpus_cases"), f"{label}.sources.corpus_cases", 1), index)
    else:
        shards = PR_BACKOUT_SHARDS
        half = selection["cases"][index::PR_BACKOUT_SHARDS] if index < PR_BACKOUT_SHARDS else None
        if half is None or step.get("selected_cases") != half:
            raise ValueError(f"{label}: a PR's back-out checks must be backout-0 to backout-{PR_BACKOUT_SHARDS - 1}, "
                             f"each on exactly its half of the PR selection's cases")
        cases = len(half)
    report = step.get("backout")
    if (integer(step.get("shard_index"), f"{label}.shard_index") != index or
            integer(step.get("shard_count"), f"{label}.shard_count", 1) != shards or
            integer(step.get("cases"), f"{label}.cases") != cases or cases < 1 or
            not isinstance(report, dict) or integer(report.get("programs"), f"{label}.backout.programs") != cases or
            not isinstance(report.get("modes"), dict) or tuple(report["modes"]) != BACKOUT_MODES):
        raise ValueError(f"{label}: expected shard {index} of {shards}, its {cases} corpus cases, in modes {list(BACKOUT_MODES)}")
    for mode, counts in report["modes"].items():
        if (not isinstance(counts, dict) or integer(counts.get("programs"), f"{label}.{mode}.programs") != cases or
                integer(counts.get("same"), f"{label}.{mode}.same") != cases):
            raise ValueError(f"{label}: {mode}: every one of the shard's {cases} cases must compile the same")
        integer(counts.get("backouts"), f"{label}.{mode}.backouts")
    oracle = step.get("oracle")
    if not isinstance(oracle, dict) or integer(oracle.get("programs"), f"{label}.oracle.programs") != cases:
        raise ValueError(f"{label}: expected the restart oracle on the shard's {cases} cases")
    restarted = integer(oracle.get("restarted"), f"{label}.oracle.restarted", 0 if selection is not None else 1)
    integer(oracle.get("rejected"), f"{label}.oracle.rejected")
    if (integer(oracle.get("same"), f"{label}.oracle.same") != restarted or
            integer(oracle.get("unfinished"), f"{label}.oracle.unfinished") != 0):
        raise ValueError(f"{label}: every case that restarts must compile once from its final facts as its attempts did")


def hosted_ir_cases(corpus_cases, index):
    """How many of CORPUS_CASES cases shard INDEX of HOSTED_IR_SHARDS holds (tests/verify.sh's sample_cases)."""
    return len(range(index, corpus_cases, HOSTED_IR_SHARDS))
# The kinds of program whose run takes the CPython-hosted driver past the IR along a path of its own
# (tests/verify.sh's hosted_strata, which names the same kinds and tests them alike), of which
# tests-cpython also runs one each end to end: a test of a program's path in the checkout
HOSTED_STRATA = {
    "sigint": lambda path: b"kill -INT" in path.read_bytes(),   # (it sends itself SIGINT)
    "full": lambda path: path.with_suffix(".full").is_file(),   # (stdout /dev/full)
    "in": lambda path: path.with_suffix(".in").is_file(),       # (stdin)
    "path": lambda path: path.with_suffix(".path").is_file(),   # (PYSTACHY_PATH)
    "ffi": lambda path: re.search(rb"(?m)^(import|from) ffi( |$)", path.read_bytes()) is not None,
}


def hosted_stratum(kind, case, root=ROOT):
    """Is CASE a program of the corpus, in ROOT, of the hosted driver's path KIND (HOSTED_STRATA)?"""
    if not isinstance(case, str) or not re.fullmatch(r"tests/programs/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.py", case):
        return False
    path = root / case
    return path.is_file() and path.with_suffix(".out").is_file() and HOSTED_STRATA[kind](path)


def hosted_sample(strata, root=ROOT):
    """tests-cpython's end-to-end sample in ROOT (tests/verify.sh): the cases at positions 0 modulo
    HOSTED_SAMPLE_OF of tests/corpus.sh's corpus, listed in C order as verify.sh lists it, and the
    programs STRATA names, once each, in the corpus's order."""
    cases = subprocess.run(["sh", "-c", ". tests/corpus.sh; LC_ALL=C; export LC_ALL; corpus"], cwd=root,
                           env={**os.environ, "LC_ALL": "C"}, check=True, capture_output=True, text=True,
                           timeout=60).stdout.splitlines()
    if not cases:
        raise ValueError(f"{root}: no case in the corpus")
    wanted = set(cases[::HOSTED_SAMPLE_OF]) | set(strata.values())
    return [case for case in cases if case in wanted]


def parse_groups(text):
    """Read the harness's public contract, checking that no check is omitted or repeated."""
    groups = {}
    for line in text.splitlines():
        words = line.split()
        if not words:
            continue
        name, *steps = words
        if name in groups:
            raise ValueError(f"duplicate group in --list: {name}")
        if not steps or steps[0] != "bootstrap" or len(set(steps)) != len(steps):
            raise ValueError(f"invalid step list for {name}: bootstrap must come first, once")
        groups[name] = steps
    if not groups or next(iter(groups)) != "all" or len(groups) < 2:
        raise ValueError("--list must begin with all, followed by the CI groups")
    if "bootstrap" in groups and groups["bootstrap"] != ["bootstrap"]:
        raise ValueError("the bootstrap producer must run only bootstrap")
    covered = Counter(step for name, steps in groups.items() if name != "all"
                      for step in steps if step != "bootstrap")
    if covered != Counter(groups["all"][1:]):
        raise ValueError("CI groups must cover every all step exactly once, except bootstrap")
    return groups


def scaling_shapes():
    """The shapes of tools/scaling.py, which scaling-0 and scaling-1 share out."""
    spec = importlib.util.spec_from_file_location("scaling", ROOT / "tools/scaling.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(module.SHAPES)


def load_groups(profile="full"):
    if profile not in ("full", "pr"):
        raise ValueError(f"unknown verification profile: {profile}")
    result = subprocess.run([str(ROOT / "tests/verify.sh"), "--list"], cwd=ROOT,
                            env={**os.environ, "VERIFY_PROFILE": profile},
                            check=True, capture_output=True, text=True, timeout=10)
    return parse_groups(result.stdout)


def pr_selection():
    """Recompute the PR selection from trusted checkout inputs, never from an artifact's list."""
    import ci_sample
    base = os.environ.get("CI_BASE_SHA") or None
    return ci_sample.manifest(root=ROOT, base=base)


def case_checks(cases, modes):
    """Count tests/run.sh's exact checks, as tests/verify.sh's checks does."""
    import ci_sample
    return ci_sample.expected_checks(cases, modes, root=ROOT)


def validate_pr_case_step(step, selection, label):
    """Bind the PR step's exact cases and counts to the independent full shard or sparse sample."""
    name = step["name"]
    if name.startswith("tests-native-"):
        index = int(name.rsplit("-", 1)[1])
        count = PR_NATIVE_SHARDS[PR_NATIVE_STEPS[name]]
        selected = subprocess.run(["sh", "-c", f". tests/corpus.sh; corpus_shard {index} {count}"], cwd=ROOT,
                                  env={**os.environ, "LC_ALL": "C"}, check=True, capture_output=True,
                                  text=True, timeout=60).stdout.splitlines()
    else:
        selected = selection["cases"]
    if not selected or step.get("selected_cases") != selected:
        raise ValueError(f"{label}: selected cases differ from the checkout's {name} selection")
    if name in GC_STEPS:
        mode = "jit" if name.startswith("gc-jit") else "aot"
        offset = GC_SAMPLE_OFFSETS[mode]
        sample = selected[offset::GC_SAMPLE_EVERY]
        rest = [case for position, case in enumerate(selected) if position % GC_SAMPLE_EVERY != offset]
        if (step["shard_cases"] != len(selected) or step["expected"] != case_checks(rest, [mode]) or
                step["stressed_sample"]["expected"] != case_checks(sample, [mode])):
            raise ValueError(f"{label}: sparse GC case/check coverage differs from its selection")
        return
    if name.startswith("ubsan-"):
        expected = 2 * case_checks(selected, ["jit"])
        if (step.get("ir_identical") is not True or step.get("modes") != ["aot", "jit"] or
                step.get("cflags") != "-fsanitize=undefined -fno-sanitize-recover=all --rtlib=compiler-rt" or
                not isinstance(step.get("jit_preload"), str) or not step["jit_preload"]):
            raise ValueError(f"{label}: missing instrumented UBSan JIT/AOT and compiler identity evidence")
    elif name in PR_NATIVE_STEPS:
        mode = PR_NATIVE_STEPS[name]
        expected = case_checks(selected, [mode])
        if step.get("compiler") != "stage2" or step.get("modes") != [mode]:
            raise ValueError(f"{label}: expected the stage-2 compiler in {mode} only")
    else:
        expected = case_checks(selected, ["jit", "aot"])
        if name.startswith("python-free-"):
            if (step.get("python_on_path") is not False or step.get("ir_identical") is not True or
                    not isinstance(step.get("path_tools"), list) or not step["path_tools"] or
                    any(str(tool).startswith("python") for tool in step["path_tools"])):
                raise ValueError(f"{label}: missing Python-free rebuild and PATH isolation evidence")
        elif step.get("compiler") != "stage2" or step.get("modes") != ["jit", "aot"]:
            raise ValueError(f"{label}: expected the stage-2 compiler in JIT and AOT")
        if name.startswith("tests-opt-off-") and step.get("PYSTACHY_OPT") != ["-all"]:
            raise ValueError(f"{label}: all optimization passes must be disabled")
    if step["expected"] != expected:
        raise ValueError(f"{label}: check count differs from its exact selected cases")


def validate_pr_native_coverage(reports):
    """Require every case in each execution mode exactly once, including opt-in baselines.

    Both mode groups keep the full corpus: rejection and parser checks repeat, while every
    accepted program runs exactly once in JIT and once in AOT. Counts alone cannot prove this.
    """
    import ci_sample
    cases = ci_sample.corpus(ROOT)
    steps = [step for report in reports.values() for step in report["steps"]
             if step["name"].startswith("tests-native")]
    if Counter(step["name"] for step in steps) != Counter(PR_NATIVE_STEPS.keys()):
        raise ValueError("PR native coverage requires four complete JIT quarters and four AOT quarters")
    pairs = []
    for step in steps:
        mode = PR_NATIVE_STEPS[step["name"]]
        if (step.get("compiler") != "stage2" or step.get("modes") != [mode] or
                step.get("passed") != step["expected"] or step.get("failed") != 0):
            raise ValueError("PR native coverage requires successful stage-2 checks in the declared mode")
        pairs.extend((case, mode) for case in step["selected_cases"])
    expected = {(case, mode) for case in cases for mode in ("jit", "aot")}
    if len(pairs) != len(expected) or set(pairs) != expected:
        raise ValueError("PR native shards must cover every corpus case and mode exactly once")
    for mode in ("jit", "aot"):
        if sum(step["expected"] for step in steps if step["modes"] == [mode]) != case_checks(cases, [mode]):
            raise ValueError(f"PR native {mode} shards must cover all execution, rejection and parser checks")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"invalid JSON number: {value}")


def number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{label}: expected a finite, nonnegative duration")
    return value


def integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label}: expected an integer >= {minimum}")
    return value


def benchmark_programs():
    """The top-level bench/*.py inputs of verify.sh, independently of an artifact's counts."""
    return sorted(path.stem for path in (ROOT / "bench").glob("*.py")
                  if path.is_file() and not path.name.startswith("."))


def validate_benchmarks(step, label):
    programs = benchmark_programs()
    if not programs:
        raise ValueError(f"{label}: no benchmark programs in the checkout")
    for field in ("programs", "identical"):
        if integer(step.get(field), f"{label}.{field}", 1) != len(programs):
            raise ValueError(f"{label}: {field} must count every bench/*.py program")
    rows = step.get("timings")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f"{label}: missing benchmark timing rows")
    names = [row.get("name") for row in rows]
    if any(not isinstance(name, str) for name in names) or sorted(names) != programs:
        raise ValueError(f"{label}: timing rows must name every bench/*.py program exactly once")
    for row in rows:
        case = f"{label}.{row['name']}"
        if row.get("identical") is not True:
            raise ValueError(f"{case}: missing CPython/JIT/AOT output parity")
        for field in ("cpython_seconds", "jit_seconds", "aot_build_seconds", "aot_seconds"):
            if number(row.get(field), f"{case}.{field}") == 0:
                raise ValueError(f"{case}.{field}: expected a positive duration")


def validate_report(report, group, expected, profile="full", selection=None):
    if not isinstance(report, dict) or report.get("project") != "Pystachy":
        raise ValueError(f"{group}: not a Pystachy verification report")
    if profile not in ("full", "pr") or report.get("profile", "full") != profile:
        raise ValueError(f"{group}: verification profile differs from required {profile}")
    if profile == "pr":
        selection = pr_selection() if selection is None else selection
        if report.get("selection") != selection:
            raise ValueError(f"{group}: PR selection identity differs from this checkout and base")
    sharded_steps = PR_SHARDED_STEPS if profile == "pr" else SHARDED_STEPS
    optin_cases = ([case for case in selection["cases"] if case.startswith("tests/programs/")]
                   if profile == "pr" else None)
    if report.get("result") != "pass":
        raise ValueError(f"{group}: verification did not pass")
    summary, steps = report.get("summary"), report.get("steps")
    if not isinstance(summary, dict) or not isinstance(steps, list):
        raise ValueError(f"{group}: missing summary or steps")
    names = [step.get("name") if isinstance(step, dict) else None for step in steps]
    if names != expected:
        raise ValueError(f"{group}: step names/order differ: expected {expected}, got {names}")
    for key, value in (("steps", len(expected)), ("passed", len(expected)), ("failed", 0)):
        if integer(summary.get(key), f"{group}.summary.{key}") != value:
            raise ValueError(f"{group}: summary {key} must be {value}")
    number(summary.get("seconds"), f"{group}.summary.seconds")
    for step in steps:
        label = f"{group}.{step['name']}"
        if step.get("result") != "pass":
            raise ValueError(f"{label}: step did not pass")
        number(step.get("seconds"), f"{label}.seconds")
        if "failed" in step and integer(step["failed"], f"{label}.failed") != 0:
            raise ValueError(f"{label}: failed checks")
        if "failures" in step and step["failures"] != []:
            raise ValueError(f"{label}: nonempty failures")
        if step["name"] == "gc-self":
            if (step.get("ir_identical") is not True or
                    integer(step.get("compiler_interval"), f"{label}.compiler_interval", 1) != 7000):
                raise ValueError(f"{label}: missing GC-stressed IR identity or wrong interval")
        if step["name"] == "dynany-fuzz":
            if (integer(step.get("programs"), f"{label}.programs") != 3 or
                    integer(step.get("cases"), f"{label}.cases") != 540 or
                    integer(step.get("parity_cases"), f"{label}.parity_cases") != 90 or
                    step.get("modes") != ["jit", "aot", "jit-gc", "aot-gc"] or
                    integer(step.get("program_gc_interval"), f"{label}.program_gc_interval") != 1 or
                    integer(step.get("mismatches"), f"{label}.mismatches") != 0):
                raise ValueError(f"{label}: expected 3 programs, 540 cases including 90 parity cases, JIT/AOT with program GC stress, and no mismatches")
        if step["name"] == "annotation-widening":
            annotation_widening.validate_report(step.get("widening"), ROOT, profile)
        if step["name"] == "example-cli":
            check_example_cli.validate_report(step.get("example_cli"))
        if step["name"] == "benchmarks":
            validate_benchmarks(step, label)
        if step["name"] == "aot-dead-code":
            if (integer(step.get("opt_in_symbols"), f"{label}.opt_in_symbols") != 12 or
                    step.get("programs") != ["plain", "python-int", "dynamic-any", "python-int-import", "dynamic-any-import"] or
                    step.get("compilers") != ["CPython-hosted", "stage2"]):
                raise ValueError(f"{label}: expected 12 symbol controls, plain/direct/imported opt-ins, and both compilers")
        if step["name"].startswith("dynany-optin-"):
            optin = step.get("optin")
            dynany_optin.validate_report(optin, root=ROOT, expected_cases=optin_cases)
            if (optin["shard_index"] != int(step["name"].rsplit("-", 1)[1]) or
                    optin["shard_count"] != (1 if profile == "pr" else DYNANY_SHARDS) or optin["modes"] != ["jit", "aot"]):
                raise ValueError(f"{label}: wrong dynamic Any shard or modes")
        if step["name"].startswith("python-int-optin-"):
            optin = step.get("python_int_optin")
            python_int_gate.validate_report(optin, root=ROOT, expected_cases=optin_cases)
            if (optin["shard_index"] != int(step["name"].rsplit("-", 1)[1]) or
                    optin["shard_count"] != (1 if profile == "pr" else PYTHON_INT_SHARDS) or optin["modes"] != ["jit", "aot"] or
                    optin["gc_stress"] is not False):
                raise ValueError(f"{label}: wrong promoting-int shard, modes or GC setting")
        if step["name"] in GC_STEPS:
            # program stress alone (tests_compiler_interval 0) on the shard's other cases, and its sample
            # with the compiler's too: as many cases as positions OFFSET modulo EVERY in the shard, all of
            # them run, and with the others as many as the shard holds
            mode = "jit" if step["name"].startswith("gc-jit") else "aot"
            if (step.get("modes") != [mode] or
                    integer(step.get("tests_compiler_interval"), f"{label}.tests_compiler_interval") != 0 or
                    integer(step.get("tests_interval"), f"{label}.tests_interval", 1) != 1):
                raise ValueError(f"{label}: wrong GC stress mode or intervals")
            sample = step.get("stressed_sample")
            if not isinstance(sample, dict):
                raise ValueError(f"{label}: missing the sample run with the compiler GC-stressed")
            offset = GC_SAMPLE_OFFSETS[mode]
            shard_cases = integer(step.get("shard_cases"), f"{label}.shard_cases", 1)
            if (integer(sample.get("every"), f"{label}.stressed_sample.every", 1) != GC_SAMPLE_EVERY or
                    integer(sample.get("offset"), f"{label}.stressed_sample.offset") != offset or
                    integer(sample.get("cases"), f"{label}.stressed_sample.cases", 1) !=
                    len(range(offset, shard_cases, GC_SAMPLE_EVERY)) or
                    integer(step.get("cases"), f"{label}.cases", 1) + sample["cases"] != shard_cases or
                    integer(sample.get("tests_compiler_interval"), f"{label}.stressed_sample.tests_compiler_interval",
                            1) != GC_COMPILER_INTERVAL or
                    integer(sample.get("tests_interval"), f"{label}.stressed_sample.tests_interval", 1) != 1 or
                    integer(sample.get("passed"), f"{label}.stressed_sample.passed") !=
                    integer(sample.get("expected"), f"{label}.stressed_sample.expected", 1) or
                    integer(sample.get("failed"), f"{label}.stressed_sample.failed") != 0 or
                    sample.get("failures") != []):
                raise ValueError(f"{label}: the sample must be the shard's cases at positions {offset} modulo "
                                 f"{GC_SAMPLE_EVERY}, the program-stressed run its others, and the sample must run "
                                 f"completely with the compiler collecting every {GC_COMPILER_INTERVAL} allocations")
        if step["name"] in GC_IR_STEPS:
            if (step.get("ir_identical") is not True or step.get("runtime_identical") is not True or
                    step.get("reference") != "stage2" or
                    integer(step.get("compiler_interval"), f"{label}.compiler_interval", 1) != GC_COMPILER_INTERVAL or
                    integer(step.get("ir_cases"), f"{label}.ir_cases", 1) < 1 or
                    integer(step.get("check_cases"), f"{label}.check_cases") < 0 or
                    step.get("check_identical") is not True):
                raise ValueError(f"{label}: the compiler collecting every {GC_COMPILER_INTERVAL} allocations must "
                                 "compile its third of the corpus and runtime.py as stage 2 does")
        if step["name"] == "tests-cpython":
            # Every case compiled alike by both compilers, every syntax case checked alike, and the
            # sample's end-to-end checks (counted below as a suite step's)
            sources = report.get("sources") if isinstance(report.get("sources"), dict) else {}
            corpus_cases = integer(sources.get("corpus_cases"), f"{group}.sources.corpus_cases", 1)
            if (step.get("ir_identical") is not True or step.get("reference") != "stage2" or
                    integer(step.get("ir_shard_index"), f"{label}.ir_shard_index") != 0 or
                    integer(step.get("ir_shard_count"), f"{label}.ir_shard_count", 1) != HOSTED_IR_SHARDS or
                    integer(step.get("ir_cases"), f"{label}.ir_cases", 1) != hosted_ir_cases(corpus_cases, 0) or
                    integer(step.get("check_cases"), f"{label}.check_cases", 1) !=
                    integer(sources.get("syntax_cases"), f"{group}.sources.syntax_cases", 1) or
                    step.get("modes") != ["jit", "aot"] or
                    integer(step.get("sample_index"), f"{label}.sample_index") != 0 or
                    integer(step.get("sample_count"), f"{label}.sample_count", 1) != HOSTED_SAMPLE_OF or
                    step.get("check_identical") is not True):
                raise ValueError(f"{label}: the CPython-hosted compiler must match stage 2 on every case "
                                 f"of shard 0 of {HOSTED_IR_SHARDS} and run shard 0 of {HOSTED_SAMPLE_OF} end "
                                 "to end, JIT and AOT")
            # (the sample, whose checks the step's count holds, includes a program of each kind)
            sample, strata = step.get("sample"), step.get("sample_strata")
            if (not isinstance(sample, list) or not all(isinstance(case, str) for case in sample) or
                    len(set(sample)) != len(sample) or
                    integer(step.get("sample_cases"), f"{label}.sample_cases", 1) != len(sample) or
                    not isinstance(strata, dict) or set(strata) != set(HOSTED_STRATA) or
                    not all(case in sample and hosted_stratum(kind, case) for kind, case in strata.items())):
                raise ValueError(f"{label}: the end-to-end sample must hold a program of each kind "
                                 f"{', '.join(HOSTED_STRATA)} of this checkout's corpus")
            # (and the rest of it: this checkout's cases of shard 0 of HOSTED_SAMPLE_OF, in the corpus's order)
            if sample != hosted_sample(strata):
                raise ValueError(f"{label}: the end-to-end sample must be this checkout's cases at positions 0 "
                                 f"modulo {HOSTED_SAMPLE_OF} of its corpus in C order and the program of each "
                                 "kind, once each, in the corpus's order")
        if step["name"] == "tests-cpython-1":
            # The rest of the corpus, compared alike: with tests-cpython's half, every case
            sources = report.get("sources") if isinstance(report.get("sources"), dict) else {}
            corpus_cases = integer(sources.get("corpus_cases"), f"{group}.sources.corpus_cases", 1)
            if (step.get("ir_identical") is not True or step.get("reference") != "stage2" or
                    step.get("compiler") != "CPython-hosted" or
                    integer(step.get("ir_shard_index"), f"{label}.ir_shard_index") != 1 or
                    integer(step.get("ir_shard_count"), f"{label}.ir_shard_count", 1) != HOSTED_IR_SHARDS or
                    integer(step.get("ir_cases"), f"{label}.ir_cases") != hosted_ir_cases(corpus_cases, 1)):
                raise ValueError(f"{label}: the CPython-hosted compiler must match stage 2 on every case "
                                 f"of shard 1 of {HOSTED_IR_SHARDS}")
        if step["name"] in sharded_steps and (
                integer(step.get("shard_index"), f"{label}.shard_index") != int(step["name"][-1]) or
                integer(step.get("shard_count"), f"{label}.shard_count", 1) != sharded_steps[step["name"]]):
            raise ValueError(f"{label}: wrong shard")
        if step["name"] in SCALING_STEPS:
            shapes = step.get("shapes")
            if not isinstance(shapes, list) or not shapes or not all(isinstance(x, str) for x in shapes):
                raise ValueError(f"{label}: missing the shapes it checked")
        if step["name"] in SUITE_STEPS:
            expected_checks = integer(step.get("expected"), f"{label}.expected", 1)
            if integer(step.get("passed"), f"{label}.passed") != expected_checks:
                raise ValueError(f"{label}: check coverage differs from expected")
            if integer(step.get("failed"), f"{label}.failed") != 0:
                raise ValueError(f"{label}: failed checks")
        if profile == "pr" and step["name"] in PR_SHARDED_STEPS:
            validate_pr_case_step(step, selection, label)
        if step["name"] in BACKOUT_STEPS:
            validate_backout_step(step, report.get("sources") if isinstance(report.get("sources"), dict) else {}, label,
                                  selection if profile == "pr" else None)
    bootstrap = steps[0]
    if bootstrap.get("ir_identical") is not True or not re.fullmatch(
            r"[0-9a-f]{64}", str(bootstrap.get("ir_sha256", ""))):
        raise ValueError(f"{group}: missing successful bootstrap IR identity")
    for key in ("git", "sources", "toolchain"):
        if not isinstance(report.get(key), dict) or not report[key]:
            raise ValueError(f"{group}: missing {key} identity")
    for key in ("suite_checks", "mode_checks"):
        integer(report["sources"].get(key), f"{group}.sources.{key}", 1)
    if not re.fullmatch(r"[0-9a-f]{40}", str(report["git"].get("commit", ""))):
        raise ValueError(f"{group}: invalid git commit")


def merge_reports(directory, groups, expected_commit=None, machine=None, subset=None, profile="full"):
    """Combine every group's report, or with SUBSET only those groups (and bootstrap).

    A subset is a pull request's reduced matrix: exactly its groups must be present, and the
    combined report is labelled "subset" rather than "all", so it never stands for full verification.
    """
    if profile not in ("full", "pr"):
        raise ValueError(f"unknown verification profile: {profile}")
    if profile == "pr" and subset is not None:
        raise ValueError("the PR profile requires every compact group; --groups is only for full-profile subsets")
    selection = pr_selection() if profile == "pr" else None
    sharded_steps = PR_SHARDED_STEPS if profile == "pr" else SHARDED_STEPS
    if subset is not None and (not subset or len(set(subset)) != len(subset) or
                               any(name == "all" or name not in groups for name in subset)):
        raise ValueError(f"invalid report subset: {subset}")
    reports, paths = {}, {}
    prefix = f"{machine}-verification" if machine else "verification"
    for path in sorted(directory.rglob("verification.json")):
        report = json.loads(path.read_text(), object_pairs_hook=unique_object,
                            parse_constant=invalid_constant)
        group = report.get("group") if isinstance(report, dict) else None
        if not isinstance(group, str) or group == "all" or group not in groups:
            raise ValueError(f"{path}: unexpected group {group!r}")
        if group in reports:
            raise ValueError(f"duplicate report group: {group}")
        if path != directory / f"{prefix}-{group}" / "verification.json":
            raise ValueError(f"{group}: unexpected report path {path}")
        # The fixed-point producer is profile-independent, so its verified bundle/report is the same
        # one full verification uses. Every PR consumer must explicitly attest the sparse profile.
        validate_report(report, group, groups[group], "full" if group == "bootstrap" else profile, selection)
        if machine and report.get("platform", {}).get("machine") != machine:
            raise ValueError(f"{group}: expected {machine} platform evidence")
        reports[group], paths[group] = report, path
    # (an aarch64 merge leaves out the groups that x86-64 runs alone, and their steps)
    alone = X86_ONLY_GROUPS & set(groups) if machine == "aarch64" else frozenset()
    wanted = [name for name in groups
              if name != "all" and name not in alone and (subset is None or name in subset or name == "bootstrap")]
    if set(reports) != set(wanted):
        if set(wanted) - set(reports):
            raise ValueError(f"missing report groups: {sorted(set(wanted) - set(reports))}")
        raise ValueError(f"unexpected report groups: {sorted(set(reports) - set(wanted))}")
    shared_bootstrap = "bootstrap" in groups
    if shared_bootstrap:
        # Retain the producer's actual fixed-point proof and duration in the combined report,
        # regardless of the order in --list. Consumers report only their restore/validation work.
        wanted = ["bootstrap", *(name for name in wanted if name != "bootstrap")]
        producer = reports["bootstrap"]["steps"][0]
        bundle_id = producer.get("bootstrap_bundle_id")
        if not isinstance(bundle_id, str) or not re.fullmatch(r"[0-9a-f]{64}", bundle_id):
            raise ValueError("bootstrap: missing or invalid bootstrap bundle identity")
        if producer.get("bootstrap_reused", False) is not False:
            raise ValueError("bootstrap: producer must perform the fixed-point bootstrap")
        for group in wanted[1:]:
            bootstrap = reports[group]["steps"][0]
            if bootstrap.get("bootstrap_bundle_id") != bundle_id:
                raise ValueError(f"{group}: bootstrap bundle identity differs from producer")
            if bootstrap.get("bootstrap_reused") is not True:
                raise ValueError(f"{group}: must validate and reuse the producer's bootstrap")
    # Shards together must make as many checks as an unsharded suite of the same modes (each
    # group's suite is its last step, whose count validate_report checked). The shards of a JIT and
    # AOT suite make as many as tests/verify.sh counts in the whole corpus (sources.suite_checks, the
    # same in every report: see the identities below), opt-off's once per PYSTACHY_OPT setting. The
    # group kind-I runs shard I of its suite step, of as many as SHARDED_STEPS gives that step.
    suite = reports[wanted[0]]["sources"]["suite_checks"]
    for kind, prefix, what in (("native", "tests-native", "native"), ("opt-off", "tests-opt-off", "opt-off"),
                               ("python-free", "python-free", "python-free")):
        if profile == "pr" and kind == "native":
            continue  # The PR's separate execution modes have an exact case×mode contract below.
        count = sharded_steps[f"{prefix}-0"]
        shards = [reports[f"{kind}-{index}"]["steps"][-1] for index in range(count) if f"{kind}-{index}" in reports]
        if len(shards) < count:
            continue
        runs = 1
        if kind == "opt-off":
            settings = shards[0].get("PYSTACHY_OPT")
            if (not isinstance(settings, list) or not settings or
                    any(shard.get("PYSTACHY_OPT") != settings for shard in shards)):
                raise ValueError("opt-off shards must run the same PYSTACHY_OPT settings")
            runs = len(settings)
        if sum(shard["expected"] for shard in shards) != suite * runs:
            raise ValueError(f"{what} shards must cover the same full-suite check count as the corpus")
    # The shards of a GC suite, which runs in one mode, make as many as the corpus has in one mode
    # (sources.mode_checks), their stressed samples included, and hold as many cases as it does
    # (sources.corpus_cases); the UBSan sevenths, which run in both modes one at a time, twice as many.
    mode_checks = reports[wanted[0]]["sources"]["mode_checks"]
    if profile == "pr":
        validate_pr_native_coverage(reports)

    def checks(group):
        step = reports[group]["steps"][-1]
        return step["expected"] + (step["stressed_sample"]["expected"] if step["name"] in GC_STEPS else 0)
    for shards, runs, what in ((("gc-jit-0", "gc-jit-1"), 1, "GC JIT"),
                               (("gc-aot-0", "gc-aot-1", "gc-aot-2"), 1, "GC AOT"),
                               (tuple(f"ubsan-{index}" for index in range(SHARDED_STEPS["ubsan-0"])), 2, "UBSan")):
        if not all(group in reports for group in shards):
            continue
        if sum(checks(group) for group in shards) != mode_checks * runs:
            raise ValueError(f"{what} shards must cover the same full-suite check count as the corpus")
        if what.startswith("GC") and (
                sum(reports[group]["steps"][-1]["shard_cases"] for group in shards) !=
                integer(reports[wanted[0]]["sources"].get("corpus_cases"), "sources.corpus_cases", 1)):
            raise ValueError(f"{what} shards must hold every corpus case between them")
    # The gc-ir quarters compile every case of the corpus once with the stressed compiler (by count:
    # gc_shard_cases's quarters are disjoint) and check every syntax case, which the GC suites, compiled
    # by stage 2 unstressed, rely on: a contract without them cannot drop them either.
    gc_ir = [step for report in reports.values() for step in report["steps"] if step["name"] in GC_IR_STEPS]
    gc_suites = [step["name"] for report in reports.values() for step in report["steps"] if step["name"] in GC_STEPS]
    if profile == "full" and (gc_ir or gc_suites):
        sources = reports[wanted[0]]["sources"]
        if (sorted(step["name"] for step in gc_ir) != list(GC_IR_STEPS) or
                sum(step["ir_cases"] for step in gc_ir) !=
                integer(sources.get("corpus_cases"), "sources.corpus_cases", 1) or
                sum(step["check_cases"] for step in gc_ir) !=
                integer(sources.get("syntax_cases"), "sources.syntax_cases", 1)):
            raise ValueError(f"{(gc_suites or ['gc-ir'])[0]}: the gc-ir shards must compile every corpus case "
                             f"once, and check every syntax case, with the compiler collecting every "
                             f"{GC_COMPILER_INTERVAL} allocations")
    halves = {step["name"]: step["shapes"] for report in reports.values() for step in report["steps"]
              if step["name"] in SCALING_STEPS}
    if len(halves) == len(SCALING_STEPS):
        checked = [shape for name in SCALING_STEPS for shape in halves[name]]
        if sorted(checked) != sorted(scaling_shapes()):
            raise ValueError("scaling-0 and scaling-1 must check every shape of tools/scaling.py, each once")
    int_reports = [step["python_int_optin"] for report in reports.values() for step in report["steps"]
                   if step["name"].startswith("python-int-optin-")]
    if int_reports:
        int_shards = 1 if profile == "pr" else PYTHON_INT_SHARDS
        if len(int_reports) != int_shards:
            raise ValueError(f"promoting-int compatibility requires all {int_shards} shards")
        if len({report["compiler_sha256"] for report in int_reports}) != 1:
            raise ValueError("promoting-int compiler identity differs between shards")
        cases = ([case for case in selection["cases"] if case.startswith("tests/programs/")]
                 if profile == "pr" else python_int_gate.programs(ROOT))
        expected_pairs = {(case, mode) for case in cases for mode in ("jit", "aot")}
        pairs = [(row["case"], row["mode"]) for report in int_reports for row in report["results"]]
        if len(pairs) != len(expected_pairs) or set(pairs) != expected_pairs:
            raise ValueError("promoting-int shards must cover every selected corpus case and mode exactly once")
    # An opt-in sweep run with --native-suite left the baselines of its exact expected failures and
    # the AOT checks of byte-identical IR ("native-ir") to tests-native: require its full suite,
    # JIT and AOT with the stage-2 compiler, whatever shards it runs in.
    deferring = [step["name"] for report in reports.values() for step in report["steps"]
                 if (step["name"].startswith("dynany-optin-") and step["optin"]["native_suite"]) or
                 (step["name"].startswith("python-int-optin-") and step["python_int_optin"]["native_suite"])]
    # PR coverage was proven by exact case×mode identity above, including every deferred baseline.
    if deferring and profile != "pr":
        native = [step for report in reports.values() for step in report["steps"]
                  if step["name"].startswith("tests-native")]
        if (not native or sum(step["expected"] for step in native) != suite or
                any(step.get("compiler") != "stage2" or step.get("modes") != ["jit", "aot"] or
                    step.get("passed") != step["expected"] or step.get("failed") != 0 for step in native)):
            raise ValueError(f"{deferring[0]}: defers to tests-native, whose complete stage-2 JIT and AOT suite is missing")
    first = reports[wanted[0]]
    commit = first["git"]["commit"]
    if expected_commit is not None and commit != expected_commit:
        raise ValueError(f"report commit {commit} differs from checkout {expected_commit}")
    identity = {"git.commit": commit, "sources": first["sources"], "toolchain": first["toolchain"]}
    steps, timings = {}, []
    for group in wanted:
        report = reports[group]
        current = {"git.commit": report["git"]["commit"], "sources": report["sources"],
                   "toolchain": report["toolchain"]}
        for key, value in identity.items():
            if json.dumps(current[key], sort_keys=True) != json.dumps(value, sort_keys=True):
                raise ValueError(f"{group}: {key} identity differs between groups")
        if report["steps"][0]["ir_sha256"] != first["steps"][0]["ir_sha256"]:
            raise ValueError(f"{group}: bootstrap IR hash differs between groups")
        for step in report["steps"]:
            if step["name"] in steps:
                continue  # Only bootstrap is repeated: the --list contract checked this.
            step = copy.deepcopy(step)
            step["ci_group"] = group
            if isinstance(step.get("log"), str) and step["log"].startswith("build/"):
                step["log"] = str(paths[group].parent / step["log"][len("build/"):])
            steps[step["name"]] = step
        timings.append({"group": group, "seconds": report["summary"]["seconds"],
                        "steps": report["summary"]["steps"], "report": str(paths[group]),
                        "platform": report.get("platform", {})})
    result = copy.deepcopy(first)
    result["profile"] = profile
    result["group"] = "pr" if profile == "pr" else "all" if subset is None else "subset"
    if profile == "pr":
        result["selection"] = selection
    left = {step for name in alone for step in groups[name] if step != "bootstrap"}
    result["steps"] = [steps[name] for name in groups["all"] if (subset is None and name not in left) or name in steps]
    maximum = round(max(timing["seconds"] for timing in timings), 3)
    critical_path = maximum
    if shared_bootstrap:
        critical_path = round(reports["bootstrap"]["summary"]["seconds"] +
                              max((timing["seconds"] for timing in timings if timing["group"] != "bootstrap"),
                                  default=0), 3)
    result["summary"] = {"steps": len(result["steps"]), "passed": len(result["steps"]),
                         "failed": 0, "seconds": critical_path}
    result["timestamp_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    result["ci"] = {"groups": timings, "max_group_seconds": maximum,
                    "critical_path_seconds": critical_path,
                    "runner_seconds": round(sum(timing["seconds"] for timing in timings), 3),
                    "timing_scope": ("verification only; bootstrap then parallel groups; " if shared_bootstrap
                                     else "verification only; parallel groups; ") +
                                    "excludes queue, setup and artifact transfer"}
    if subset is not None:
        result["ci"]["subset"] = wanted
    if alone:
        result["ci"]["x86_64_only"] = sorted(alone)  # (run, and merged, with x86-64's report)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="downloaded verification artifacts")
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--machine", choices=("x86_64", "aarch64"),
                        help="require this native architecture and its namespaced artifacts")
    parser.add_argument("--groups", help="comma-separated groups of a reduced pull-request matrix: require "
                        "exactly these and bootstrap, and label the combined report subset")
    parser.add_argument("--profile", choices=("full", "pr"), default="full",
                        help="verification contract to require (default: full; sparse PR evidence never labels all)")
    args = parser.parse_args(argv)
    subset = args.groups.split(",") if args.groups is not None else None
    try:
        groups = load_groups(args.profile)
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                                capture_output=True, text=True, timeout=10).stdout.strip()
        result = merge_reports(args.directory, groups, commit, args.machine, subset, args.profile)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        result = {"project": "Pystachy", "profile": args.profile,
                  "group": "pr" if args.profile == "pr" else "all" if subset is None else "subset", "result": "fail", "error": str(exc),
                  "summary": {"steps": 0, "passed": 0, "failed": 1, "seconds": 0}, "steps": []}
        print(f"verification merge: {exc}", file=sys.stderr)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if result["result"] != "pass":
        return 1
    scope = "PR verification" if args.profile == "pr" else "verification" if subset is None else "verification subset"
    print(f"{scope}: {len(result['steps'])} checks passed across {len(result['ci']['groups'])} groups")
    return 0


if __name__ == "__main__":
    sys.exit(main())
