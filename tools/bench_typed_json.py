"""Correctness-gated direct-schema versus JSONValue-tree-and-conversion benchmark.

Run serially on one core. The independent CPython generic path is the full-output
oracle. A sample is accepted only after its command succeeds, every field passes
the shared consumer's assertions, stdout matches, and its timing is finite.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import statistics
import subprocess
import sys
import tempfile
import time

from bench_extended import digest, metadata, positive, summary


ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "bench/typed_json"


def fixture(count):
    return json.dumps([
        {"id": i, "amount": 1000 + i % 1000,
         "detail": {"name": f"event-{i}-é", "tags": ["api", "paid" if i % 2 else "pending", "地域"]},
         "active": i % 3 != 0, "weight": None if i % 4 == 0 else float(i % 100) + 0.25}
        for i in range(count)
    ], ensure_ascii=False, separators=(",", ":"))


def measure(supervisor, command, env, timeout=180):
    """Small C supervisor measures wait4 RSS without the Python launcher's floor."""
    with tempfile.NamedTemporaryFile(dir=supervisor.parent) as stats:
        result = subprocess.run([str(supervisor), stats.name, str(timeout)] + command,
                                cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout + 10)
        if result.returncode:
            raise RuntimeError(f"command failed ({result.returncode}): {shlex.join(command)}\n{result.stdout[-1000:]}{result.stderr[-2000:]}")
        usage = json.load(stats)
    if usage["exit_code"] != 0 or usage["timed_out"] or usage["signal"]:
        raise ValueError("supervisor reported unsuccessful command")
    return {"command": command, "wall_s": usage["elapsed_s"], "user_s": usage["user_s"], "system_s": usage["system_s"],
            "peak_rss_bytes": usage["max_rss_native"] * (1 if sys.platform == "darwin" else 1024),
            "stdout": result.stdout, "stderr": result.stderr, "returncode": result.returncode}


def checked(record, expected):
    if record["stdout"] != expected:
        raise ValueError("complete output differs from independent CPython oracle")
    fields = record["stderr"].split()
    if len(fields) != 2 or fields[0] != "seconds":
        raise ValueError("missing timing or unexpected stderr")
    seconds = float(fields[1])
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("nonpositive or nonfinite timing")
    record["consumer_s"] = seconds
    return record


def footprint(source):
    # Source expansion alone, before ordinary inference/IR construction.
    sys.path.insert(0, str(ROOT))
    from src.pystachy_compiler.json_schema import lower_json
    from src.pystachy_compiler.lexer import Lexer
    from src.pystachy_compiler.parser import Parser

    def count(node):
        return 1 + sum(count(kid) for kid in node.kids)

    body = Parser(Lexer(source.read_text(), 1).file()).module()
    original = count(body)
    start = time.perf_counter()
    lower_json(body)
    return {"original_ast_nodes": original, "expanded_ast_nodes": count(body),
            "generated_functions": sum(n.kind == "def" and n.s.startswith("_pys_json") for n in body.kids),
            "schema_expansion_s": time.perf_counter() - start}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=str(ROOT / "pystachy"))
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--records", type=positive, default=10000)
    parser.add_argument("--loops", type=positive, default=10)
    parser.add_argument("--samples", type=positive, default=5)
    parser.add_argument("--directory", type=Path, required=True, help="new directory for binaries, input and raw results")
    parser.add_argument("--skip-cpython-timing", action="store_true", help="still run both CPython paths for complete-output validation")
    args = parser.parse_args(argv)
    directory = args.directory.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    compiler = shlex.split(args.compiler)
    env = dict(os.environ, PYTHONOPTIMIZE="0", PYTHONHASHSEED="0", PYTHONPATH=str(ROOT / "tools/rt_cpython"))
    supervisor = directory / "measure"
    cc = shlex.split(env.get("CC", "cc"))
    command = cc + ["-O2", "-std=c11", "-Wall", "-Wextra", "-Werror", str(SOURCES / "measure.c"), "-o", str(supervisor)]
    subprocess.run(command, cwd=ROOT, env=env, check=True, capture_output=True, timeout=60)
    text = fixture(args.records)
    data = directory / "events.json"
    data.write_text(text)
    report = {"metadata": metadata(compiler, env, 30), "records": args.records,
              "python": {"command": args.python, "version": subprocess.check_output([args.python, "--version"], env=env, text=True).strip(), "PYTHONOPTIMIZE": env["PYTHONOPTIMIZE"]},
              "loops": args.loops, "samples": args.samples,
              "input_bytes": data.stat().st_size, "input_sha256": digest(data),
              "rss_supervisor": {"command": command, "source_sha256": digest(SOURCES / "measure.c"), "binary_sha256": digest(supervisor)},
              "source_sha256": {str(p.relative_to(ROOT)): digest(p) for p in
                                sorted((ROOT / "lib").rglob("*.py")) + sorted(SOURCES.glob("*.py"))
                                + [Path(__file__).resolve()]}, "variants": {}}
    commands = {}
    for variant in ("generic", "direct"):
        source = SOURCES / (variant + ".py")
        executable = directory / variant
        ir = directory / (variant + ".ll")
        built = measure(supervisor, compiler + ["build", str(source), "-o", str(executable), "--emit-ir", str(ir)], env)
        if built["stdout"] or built["stderr"] or not os.access(executable, os.X_OK):
            raise ValueError("build produced diagnostics or no executable")
        info = {"compile": built, "binary_bytes": executable.stat().st_size,
                "binary_sha256": digest(executable), "ir_bytes": ir.stat().st_size,
                "ir_sha256": digest(ir), "schema_footprint": footprint(source), "runs": {}}
        report["variants"][variant] = info
        commands[variant + "_native"] = [str(executable)]
        commands[variant + "_cpython"] = [args.python, str(source)]
    runargs = [str(data), str(args.records), str(args.loops)]
    validation_args = [str(data), str(args.records), "1", "full"]
    oracle = measure(supervisor, commands["generic_cpython"] + validation_args, env)
    checked(oracle, oracle["stdout"])
    report["full_output_sha256"] = hashlib.sha256(oracle["stdout"].encode()).hexdigest()
    for label, command in commands.items():
        result = checked(measure(supervisor, command + validation_args, env), oracle["stdout"])
        # Complete output remains available once; keep each hash plus diagnostics.
        result["stdout_sha256"] = hashlib.sha256(result.pop("stdout").encode()).hexdigest()
        variant, mode = label.split("_")
        report["variants"][variant]["runs"][mode] = {"validation": result, "samples": []}
    (directory / "expected.txt").write_text(oracle["stdout"])
    expected_fields = oracle["stdout"].splitlines()[0].split()
    expected_fields[2] = str(args.loops)
    expected = " ".join(expected_fields) + "\n"
    modes = ["generic_native", "direct_native"]
    if not args.skip_cpython_timing:
        modes += ["generic_cpython", "direct_cpython"]
    for repeat in range(args.samples):
        order = modes[repeat % len(modes):] + modes[:repeat % len(modes)]
        for label in order:
            result = checked(measure(supervisor, commands[label] + runargs, env), expected)
            variant, mode = label.split("_")
            report["variants"][variant]["runs"][mode]["samples"].append(result)
    for info in report["variants"].values():
        for run in info["runs"].values():
            samples = run["samples"]
            if samples:
                run["consumer"] = summary([r["consumer_s"] for r in samples])
                run["wall"] = summary([r["wall_s"] for r in samples])
                run["median_peak_rss_bytes"] = statistics.median(r["peak_rss_bytes"] for r in samples)
    (directory / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(directory / "results.json")


if __name__ == "__main__":
    main()
