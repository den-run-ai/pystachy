"""Compare unchanged nested adjacency with explicit PairRows on one DIMACS graph.

Every build and sample must match an independent reverse-graph Dijkstra oracle.
Large inputs are supplied by the caller; the benchmark downloads nothing.
"""
import argparse
import hashlib
import heapq
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import example_bench as checked


def expected(path: Path, queries: list[str]) -> tuple[bytes, bytes, int, int]:
    reverse: list[list[tuple[int, int]]] = []
    count = 0
    advertised = -1
    with path.open() as source:
        for line in source:
            fields = line.split()
            if not fields or fields[0] == "c":
                continue
            if fields[0] == "p":
                if advertised != -1 or len(fields) != 4 or fields[1] != "sp":
                    raise ValueError("invalid graph header")
                nodes, advertised = int(fields[2]), int(fields[3])
                if nodes < 0 or advertised < 0:
                    raise ValueError("negative graph size")
                reverse = [[] for _ in range(nodes + 1)]
            elif fields[0] == "a":
                if len(fields) != 4:
                    raise ValueError("malformed arc")
                start, end, weight = map(int, fields[1:])
                if not 0 < start < len(reverse) or not 0 < end < len(reverse) or weight < 0:
                    raise ValueError("invalid arc")
                reverse[end].append((start, weight))
                count += 1
            else:
                raise ValueError("unknown DIMACS record")
    if advertised < 0 or count != advertised:
        raise ValueError("graph count mismatch")
    distances = []
    for query in queries:
        start, end = map(int, query.split(","))
        if not 0 < start < len(reverse) or not 0 < end < len(reverse):
            raise ValueError("query outside graph")
        best = {end: 0}
        heap = [(0, end)]
        answer = -1
        while heap:
            cost, node = heapq.heappop(heap)
            if cost != best[node]:
                continue
            if node == start:
                answer = cost
                break
            for previous, weight in reverse[node]:
                candidate = cost + weight
                if previous not in best or candidate < best[previous]:
                    best[previous] = candidate
                    heapq.heappush(heap, (candidate, previous))
        distances.append(answer)
    load = f"{len(reverse) - 1} {count}\n".encode()
    routes = "".join(f"{value}\n" for value in distances).encode()
    return load, routes, len(reverse) - 1, count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", required=True)
    parser.add_argument("--graph", required=True, type=Path)
    parser.add_argument("--query", action="append", default=[])
    parser.add_argument("--runs", type=int, default=7)
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    checked.positive_int(args.runs)
    compiler_path = shutil.which(args.compiler)
    if compiler_path is None:
        parser.error("--compiler must name an executable")
    compiler = Path(compiler_path).resolve(strict=True)
    compiler_sha = hashlib.sha256(compiler.read_bytes()).hexdigest()
    graph = args.graph.resolve(strict=True)
    root = Path(__file__).resolve().parents[2]
    folder = Path(__file__).resolve().parent
    work = root / "build" / "graph-storage"
    work.mkdir(parents=True, exist_ok=True)
    pinned = None
    if hasattr(os, "sched_getaffinity"):
        pinned = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {pinned})
    load, routes, nodes, arcs = expected(graph, args.query)
    source_files = sorted(folder.rglob("*.py"))
    source_hashes = {str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_files}
    graph_hash = hashlib.sha256(graph.read_bytes()).hexdigest()
    sources = {"nested": folder / "upstream/road_routing.py", "compact": folder / "road_compact.py"}
    commands = {"cpython_" + name: [sys.executable, str(path)] for name, path in sources.items()}
    builds = {}
    for name, source in sources.items():
        executable = work / name
        executable.unlink(missing_ok=True)
        command = [str(compiler), "build", str(source), "-O2", "-o", str(executable)]
        start = time.perf_counter()
        built = checked.execute(command)
        elapsed = time.perf_counter() - start
        built.check_returncode()
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise RuntimeError("build did not produce an executable")
        builds[name] = {"command": command, "wall_s": elapsed,
                        "stdout": built.stdout.decode(), "stderr": built.stderr.decode(),
                        "bytes": executable.stat().st_size,
                        "sha256": hashlib.sha256(executable.read_bytes()).hexdigest()}
        commands["aot_" + name] = [str(executable)]
    cases = [("load", [], load)]
    if args.query:
        cases.append(("routes", args.query, routes))
    results = {}
    for label, queries, oracle in cases:
        workers = {name: command + [str(graph), *queries] for name, command in commands.items()}
        samples = {name: [] for name in workers}
        names = list(workers)
        for repetition in range(-2, args.runs):
            order = names[repetition % len(names):] + names[:repetition % len(names)]
            for name in order:
                result = checked.run(workers[name], expected=oracle)
                if repetition >= 0:
                    samples[name].append(result.wall_s)
        results[label] = {}
        for name in names:
            rss = [checked.peak_rss(workers[name], oracle) for _ in range(3)]
            results[label][name] = {"command": workers[name], "samples_s": samples[name],
                                    "median_s": statistics.median(samples[name]),
                                    "rss_samples_kib": rss, "median_rss_kib": statistics.median(rss),
                                    "stdout": oracle.decode(), "exact_oracle_match": True}
    after = {str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_files}
    if (source_hashes != after or hashlib.sha256(graph.read_bytes()).hexdigest() != graph_hash
            or hashlib.sha256(compiler.read_bytes()).hexdigest() != compiler_sha):
        raise RuntimeError("compiler or input changed during benchmark")
    cpu_model = platform.processor()
    if Path("/proc/cpuinfo").exists():
        cpu_model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                          if line.startswith("model name")), cpu_model)
    settings = {name: os.environ.get(name, "") for name in ["PYSTACHY_LLVM", "PYSTACHY_OPT", "PYSTACHY_CFLAGS", "PYSTACHY_GC", "PYSTACHY_HOME", "PYSTACHY_PATH"]}
    report = {"schema": 1, "python": sys.version, "platform": platform.platform(), "pinned_cpu": pinned,
              "cpu_model": cpu_model, "settings": settings,
              "compiler": str(compiler), "compiler_sha256": compiler_sha,
              "compiler_version": checked.run([str(compiler), "--version"]).stdout.decode().strip(),
              "checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
              "source_sha256": source_hashes, "graph_sha256": graph_hash, "graph_bytes": graph.stat().st_size,
              "nodes": nodes, "arcs": arcs, "queries": args.query, "builds": builds, "results": results,
              "notes": ["Explicit application adaptation, not transparent list specialization",
                        "Same unchanged upstream heap; compact loader adds DIMACS validation and reserves the declared arc count",
                        "RSS uses three separate fresh supervisors; values include the operating-system process peak",
                        "Build timings can include runtime preparation; execution samples follow two validated warmups"]}
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"report": str(args.json), "results": {case: {name: {"median_s": row["median_s"], "median_rss_kib": row["median_rss_kib"]} for name, row in values.items()} for case, values in results.items()}}))


if __name__ == "__main__":
    main()
