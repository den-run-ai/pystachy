"""Compare split runtimes on the same compiler, source, CPU and validated inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import example_bench as checked


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = {
    "empty-parts": (10000000, 1), "one-byte-parts": (5000000, 1),
    "sparse": (8192, 1), "prefix": (8388608, 1), "suffix": (8388608, 1),
    "no-match": (8388608, 1), "pockets": (4194304, 1), "bounded": (8388608, 1), "small": (17, 8192),
    "multibyte": (131072, 1), "whitespace": (131072, 1),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True, help="the same native compiler for both runtime builds")
    parser.add_argument("--before-home", type=Path, required=True)
    parser.add_argument("--after-home", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=7)
    parser.add_argument("--case", choices=tuple(CASES), action="append", help="repeat to isolate selected controls")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    checked.positive_int(args.runs)
    chosen = args.case or list(CASES)
    if len(set(chosen)) != len(chosen):
        parser.error("duplicate case")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.unlink(missing_ok=True)
    compiler = args.compiler.resolve(strict=True)
    source = HERE / "workload.py"
    pinned = None
    if hasattr(os, "sched_getaffinity"):
        pinned = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {pinned})
    report = {"schema": 1, "platform": platform.platform(), "python": sys.version,
              "compiler": str(compiler), "compiler_sha256": sha(compiler),
              "compiler_version": checked.run([str(compiler), "--version"]).stdout.decode().strip(),
              "cpu": pinned, "llvm": os.getenv("PYSTACHY_LLVM"), "source_sha256": sha(source),
              "runner_sha256": sha(Path(__file__)), "runs": args.runs, "variants": {}, "cases": {},
              "environment": {k: v for k, v in os.environ.items() if k.startswith("PYSTACHY_")}}
    work = ROOT / "build/split-capacity"
    commands = {}
    counted = {}
    homes = {"before": args.before_home.resolve(strict=True), "after": args.after_home.resolve(strict=True)}
    for name, home in homes.items():
        folder = work / name
        folder.mkdir(parents=True, exist_ok=True)
        executable = folder / "split"
        executable.unlink(missing_ok=True)
        cmd = ["env", "PYSTACHY_HOME=" + str(home), "PYSTACHY_CACHE=" + str(folder / "cache"),
               str(compiler), "build", str(source), "-O2", "-o", str(executable)]
        result = checked.run(cmd, expected=b"")
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise ValueError("build did not produce an executable")
        commands[name] = [str(executable)]
        counter = folder / "split-counted"
        counter.unlink(missing_ok=True)
        instrumentation = cmd[:1] + ["PYSTACHY_CFLAGS=-DPYSTACHY_PROFILE_DATA"] + cmd[1:-1] + [str(counter)]
        checked.run(instrumentation, expected=b"")
        if not counter.is_file() or not os.access(counter, os.X_OK):
            raise ValueError("counted build did not produce an executable")
        counted[name] = [str(counter)]
        report["variants"][name] = {"build_command": cmd, "build_wall_s": result.wall_s,
                                    "binary_bytes": executable.stat().st_size, "binary_sha256": sha(executable),
                                    "counter_build": instrumentation, "counter_sha256": sha(counter),
                                    "runtime_sha256": {k: sha(home / k) for k in ("runtime.c", "runtime.py")}}
    for case in chosen:
        n, loops = CASES[case]
        # Check every field using an independent per-case rule, on all three
        # implementations. Exclude this full scan (and its allocations) from RSS/time.
        oracle = checked.run([sys.executable, str(source), case, str(n), str(loops), "validate"]).stdout
        for cmd in commands.values():
            checked.run(cmd + [case, str(n), str(loops), "validate"], expected=oracle)
        row = {"size_parameter": n, "loops": loops, "stdout": oracle.decode(), "variants": {}}
        values = {name: [] for name in commands}
        for i in range(-1, args.runs):
            for name in (("before", "after") if i % 2 == 0 else ("after", "before")):
                sample = checked.run(commands[name] + [case, str(n), str(loops), "time"],
                                     expected=oracle, timing_labels=("split",))
                if i >= 0:
                    values[name].append(sample.timings["split"])
        for name in commands:
            rss = [checked.peak_rss(commands[name] + [case, str(n), "1", "rss"], oracle) for _ in range(3)]
            profile = checked.execute(counted[name] + [case, str(n), "1", "rss"])
            prefix = b"pystachy-data: "
            if (profile.returncode or profile.stdout != oracle or not profile.stderr.startswith(prefix)
                    or len(profile.stderr.splitlines()) != 1):
                raise ValueError("instrumented split failed validation: " + case)
            counts = json.loads(profile.stderr[len(prefix):])
            if counts.get("schema") != 1 or type(counts.get("c_gc_requested_bytes")) is not int:
                raise ValueError("invalid allocation profile")
            row["variants"][name] = {"time_s": values[name], "median_s": statistics.median(values[name]),
                                     "rss_kib": rss, "median_rss_kib": statistics.median(rss),
                                     "one_process_counters": counts}
        report["cases"][case] = row
    for name, home in homes.items():
        if {k: sha(home / k) for k in ("runtime.c", "runtime.py")} != report["variants"][name]["runtime_sha256"]:
            raise ValueError("runtime changed during benchmark")
    if sha(source) != report["source_sha256"] or sha(compiler) != report["compiler_sha256"]:
        raise ValueError("compiler or workload changed during benchmark")
    report["limits"] = ["One warmup then alternating samples. Split-only time; validation and input generation excluded.",
                        "Linux RSS is a process maximum measured from a fresh Python supervisor; small cases have a supervisor floor.",
                        "One shared host; differences in short controls are descriptive, not a gating timing threshold."]
    tmp = args.output.with_suffix(args.output.suffix + ".tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n")
    tmp.replace(args.output)
    print(args.output)


if __name__ == "__main__":
    main()
