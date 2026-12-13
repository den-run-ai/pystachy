"""Compare warm program-cache hits on Imre's unchanged two-module road router (Linux)."""
import argparse
import hashlib
import json
import os
import resource
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path


SOURCES = {
    "road_routing.py": "be6c3d8d1ef4aea4b596e6fc7770c1bd8923b2368cd3997843675796ab03489a",
    "route_planner.py": "e8cb19bd745d8ebacfc7b43c967b3657aef7506df804e7c643da4be4ad23a163",
}
GRAPH = b"p sp 3 3\na 1 2 3\na 2 3 4\na 1 3 20\n"


def checked_run(command: list[str], env: dict[str, str], cwd: Path, trace: bool = False) -> dict:
    if trace:
        env = {**env, "PYSTACHY_PROGRAM_CACHE_TRACE": "1"}
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    run = subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=300)
    elapsed = time.perf_counter() - start
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    expected_err = b"pystachy program cache: hit\n" if trace else b""
    if (run.returncode, run.stdout, run.stderr) != (0, b"7\n", expected_err):
        raise SystemExit(f"unexpected result from {command}: "
                         f"{run.returncode}, stdout={run.stdout!r}, stderr={run.stderr!r}")
    return {"elapsed_s": elapsed, "user_s": after.ru_utime - before.ru_utime,
            "system_s": after.ru_stime - before.ru_stime}


def compare(args, work: Path) -> dict:
    for name, digest in SOURCES.items():
        data = (args.imre / "examples" / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"source checksum mismatch: {name}")
        (work / name).write_bytes(data)
    (work / "tiny.gr").write_bytes(GRAPH)
    # Use the same release shell launcher, each with its own compiler and lib.
    main_launcher = args.release.resolve() / "bin/pystachy"
    branch_launcher = work / "install/bin/pystachy"
    branch_launcher.parent.mkdir(parents=True)
    shutil.copy2(main_launcher, branch_launcher)
    libexec = work / "install/libexec"
    libexec.mkdir()
    (libexec / "pystachy").symlink_to(args.candidate.resolve(), target_is_directory=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("PYSTACHY_", "IMRE_")) and k != "PYTHONPATH"}
    env.update(PYSTACHY_LLVM=str(args.llvm.resolve()), PYTHONHASHSEED="0", LC_ALL="C.UTF-8")
    variants = {}
    for key, launcher in (("main", main_launcher), ("branch", branch_launcher)):
        command = [str(launcher), "run", str(work / "road_routing.py"), str(work / "tiny.gr"), "1,3"]
        settings = {**env, "PYSTACHY_CACHE": str(work / (key + "-cache"))}
        checked_run(command, settings, work)
        checked_run(command, settings, work, trace=True)
        variants[key] = (command, settings)
    samples: dict[str, list[dict]] = {key: [] for key in variants}
    for index in range(args.pairs):
        for key in (("main", "branch") if index % 2 == 0 else ("branch", "main")):
            samples[key].append({**checked_run(*variants[key], cwd=work), "round": index})
    for command, settings in variants.values():
        checked_run(command, settings, work, trace=True)
    medians = {k: statistics.median(row["elapsed_s"] for row in rows) for k, rows in samples.items()}
    return {"samples": samples, "median_elapsed_s": medians, "speedup": medians["main"] / medians["branch"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True, type=Path, help="extracted baseline release prefix")
    parser.add_argument("--candidate", required=True, type=Path, help="built candidate checkout")
    parser.add_argument("--imre", required=True, type=Path, help="checkout with the pinned example sources")
    parser.add_argument("--llvm", required=True, type=Path, help="complete LLVM 18 bin directory")
    parser.add_argument("--pairs", type=int, default=15)
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("--pairs must be positive")
    os.sched_setaffinity(0, {args.cpu})
    with tempfile.TemporaryDirectory(prefix="pystachy-cache-pair-") as directory:
        print(json.dumps(compare(args, Path(directory)), indent=2))


if __name__ == "__main__":
    main()
