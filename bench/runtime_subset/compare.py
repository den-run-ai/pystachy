"""Paired before/after JIT/AOT timings with exact CPython checksum validation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time

SOURCE = Path(__file__).with_name("workload.py").resolve()
INT_TEXT = Path(__file__).with_name("int_text.py").resolve()
REDUCTIONS = Path(__file__).with_name("reductions.py").resolve()
NUMERIC = Path(__file__).with_name("numeric.py").resolve()
INTEGERS = Path(__file__).with_name("integers.py").resolve()
LISTS = Path(__file__).with_name("lists.py").resolve()
TABLES = Path(__file__).with_name("tables.py").resolve()
DICTS = Path(__file__).with_name("dicts.py").resolve()
WALKS = Path(__file__).with_name("walks.py").resolve()
KEYS = Path(__file__).with_name("keys.py").resolve()
STRS = Path(__file__).with_name("strs.py").resolve()
TEXT = Path(__file__).with_name("text.py").resolve()
TUPLES = Path(__file__).with_name("tuples.py").resolve()
SORTS = Path(__file__).with_name("sorts.py").resolve()
DYNAMIC = Path(__file__).with_name("dynamic.py").resolve()
DYN_ITEMS = Path(__file__).with_name("dyn_items.py").resolve()
TEXT_CODECS = Path(__file__).with_name("text_codecs.py").resolve()
TEXT_FILES = Path(__file__).with_name("text_files.py").resolve()
# Keep the small arithmetic kernels long enough to measure without launch time.
COUNTS = {"scalar": 120000000, "range": 60000000, "power": 60000000,
          "sum-float": 5000, "sum-int": 5000, "reduction": 5000, "ascii": 5000, "unicode": 5000,
          "str-int": 20000000, "str-int-short": 20000000, "int-str": 20000000, "int-str-short": 20000000,
          "int-str-hex": 20000000, "int-str-padded": 20000000,
          "ints-any-all": 400000, "ints-any-all-short": 200000000, "ints-sum-float": 400000,
          "join": 800000, "join-bytes": 400000, "join-slice": 1200000, "path-join": 60000000,
          "hypot": 60000000, "hypot-3": 30000000, "dist-3": 40000000, "dist-64": 4000000, "fma": 150000000,
          "powmod": 3000000, "powmod-31": 3500000, "round-int": 70000000, "ints-sum": 900000,
          "floordiv": 50000000, "modulo": 50000000, "lshift": 50000000, "rshift": 50000000,
          "bit-length": 50000000, "bit-count": 50000000, "idiv-small": 50000000, "idiv-wide": 20000000,
          "list-append": 200000000, "list-append-str": 100000000, "list-short": 40000000, "list-stack": 150000000,
          "list-pop-front": 100000000, "list-insert": 60000000, "list-slice": 30000000, "list-slice-step": 30000000,
          "list-extend": 20000000, "list-reverse": 10000000, "list-index": 150000000,
          "list-add": 6000000, "list-mul": 8000000, "list-set-slice": 15000000,
          "list-in": 10000000, "list-in-str": 4000000, "list-find": 5000000, "list-remove": 8000000,
          "list-range": 10000000, "list-bytes": 8000000,
          "str-add": 60000000, "str-cat": 30000000, "str-mul": 20000000,
          "set-add": 150000000, "set-has": 150000000, "set-has-large": 60000000, "set-churn": 15000000,
          "set-str": 50000000, "set-tuple": 40000000, "set-algebra": 150000, "set-iterate": 1500000,
          "set-update-list": 500000, "set-pop": 500000, "set-compare": 1500000,
          "dict-set": 100000000, "dict-get": 150000000, "dict-get-large": 60000000, "dict-str": 60000000,
          "dict-tuple": 30000000, "dict-churn": 40000000, "dict-iterate": 600000, "dict-copy": 200000,
          "dict-pop": 150000, "dict-columns": 300000, "dict-setdefault": 60000000,
          "walk-repr-ints": 800000, "walk-repr-strs": 750000, "walk-repr-floats": 250000, "walk-repr-nested": 250000,
          "walk-eq-tuples": 800000, "walk-eq-dicts": 600000, "walk-sort-tuples": 50000, "walk-in-tuples": 1000000,
          "walk-order-lists": 6000000,
          "key-hash-tuples": 100000000, "key-str-pairs": 45000000, "key-nested": 15000000, "key-objects": 45000000,
          "key-hash-floats": 150000000,
          "str-slice": 60000000, "str-slice-step": 50000000, "str-ord": 150000000, "bytes-items": 120000000,
          "str-sort": 300000, "str-in-list": 18000000,
          "text-item": 150000000, "text-wide-item": 60000000, "text-wide-slice": 30000000, "text-wide-find": 40000000,
          "text-wide-iter": 1500000, "list-max-str": 1500000,
          "tuple-item": 200000000, "tuple-slice": 40000000, "tuple-concat": 40000000, "tuple-of-list": 20000000,
          "json-string": 400000, "text-len": 500000,
          "sort-ints": 60000, "sort-floats": 60000, "sort-strs": 20000, "sort-objects": 20000, "sort-key": 20000,
          "sort-runs": 40000,
          "dyn-eq-mixed": 250000000, "dyn-order": 250000000, "dyn-dict-keys": 60000000,
          "dyn-hash": 200000000, "dyn-in-list": 7000000, "dyn-truth": 900000000, "dyn-eq-objects": 320000000,
          "dyn-sort": 70000, "dyn-index": 40000000, "dyn-index-native": 50000000, "dyn-store": 60000000,
          "dyn-in-tuple": 15000000, "dyn-in-dict": 20000000, "dyn-len": 300000000, "dyn-slice": 12000000,
          "dyn-append-pop": 25000000,
          "latin1-read": 16000, "latin1-lines": 12000, "latin1-write": 90000, "latin1-decode": 60000, "latin1-encode": 60000,
          "utf8-read": 16000, "utf8-read-mixed": 12000, "utf8-lines": 12000, "utf8-lines-mixed": 10000,
          "utf8-read-n": 6000, "utf8-read-n-mixed": 5000}
# The cases of a later migration have a source of their own, so that workload.py keeps the hash
# that the first recorded report names.
INT_TEXT_CASES = ("str-int", "str-int-short", "int-str", "int-str-short", "int-str-hex", "int-str-padded")
REDUCTION_CASES = ("ints-any-all", "ints-any-all-short", "ints-sum-float", "join", "join-bytes", "join-slice", "path-join")
NUMERIC_CASES = ("hypot", "hypot-3", "dist-3", "dist-64", "fma", "powmod", "powmod-31", "round-int", "ints-sum")
INTEGER_CASES = ("floordiv", "modulo", "lshift", "rshift", "bit-length", "bit-count", "idiv-small", "idiv-wide")
LIST_CASES = ("list-append", "list-append-str", "list-short", "list-stack", "list-pop-front", "list-insert", "list-slice",
              "list-slice-step", "list-extend", "list-reverse", "list-index", "list-add", "list-mul", "list-set-slice",
              "list-in", "list-in-str", "list-find", "list-remove", "list-range", "list-bytes",
              "str-add", "str-cat", "str-mul")
SET_CASES = ("set-add", "set-has", "set-has-large", "set-churn", "set-str", "set-tuple", "set-algebra", "set-iterate",
             "set-update-list", "set-pop", "set-compare")
DICT_CASES = ("dict-set", "dict-get", "dict-get-large", "dict-str", "dict-tuple", "dict-churn", "dict-iterate", "dict-copy",
              "dict-pop", "dict-columns", "dict-setdefault")
WALK_CASES = ("walk-repr-ints", "walk-repr-strs", "walk-repr-floats", "walk-repr-nested", "walk-eq-tuples", "walk-eq-dicts",
              "walk-sort-tuples", "walk-in-tuples", "walk-order-lists")
KEY_CASES = ("key-hash-tuples", "key-str-pairs", "key-nested", "key-objects", "key-hash-floats")
STR_CASES = ("str-slice", "str-slice-step", "str-ord", "bytes-items", "str-sort", "str-in-list")
TEXT_CASES = ("text-item", "text-wide-item", "text-wide-slice", "text-wide-find", "text-wide-iter", "list-max-str")
TUPLE_CASES = ("tuple-item", "tuple-slice", "tuple-concat", "tuple-of-list", "json-string", "text-len")
SORT_CASES = ("sort-ints", "sort-floats", "sort-strs", "sort-objects", "sort-key", "sort-runs")
DYNAMIC_CASES = ("dyn-eq-mixed", "dyn-order", "dyn-dict-keys", "dyn-hash", "dyn-in-list", "dyn-truth", "dyn-eq-objects",
                 "dyn-sort")
DYN_ITEM_CASES = ("dyn-index", "dyn-index-native", "dyn-store", "dyn-in-tuple", "dyn-in-dict", "dyn-len", "dyn-slice",
                  "dyn-append-pop")
CODEC_CASES = ("latin1-read", "latin1-lines", "latin1-write", "latin1-decode", "latin1-encode")
FILE_CASES = ("utf8-read", "utf8-read-mixed", "utf8-lines", "utf8-lines-mixed", "utf8-read-n", "utf8-read-n-mixed")
SOURCES = dict.fromkeys(COUNTS, SOURCE)
for source, workload_cases in ((INT_TEXT, INT_TEXT_CASES), (REDUCTIONS, REDUCTION_CASES),
                               (NUMERIC, NUMERIC_CASES), (INTEGERS, INTEGER_CASES), (LISTS, LIST_CASES),
                               (TABLES, SET_CASES), (DICTS, DICT_CASES), (WALKS, WALK_CASES), (KEYS, KEY_CASES),
                               (STRS, STR_CASES), (TEXT, TEXT_CASES), (TUPLES, TUPLE_CASES), (SORTS, SORT_CASES),
                               (DYNAMIC, DYNAMIC_CASES), (DYN_ITEMS, DYN_ITEM_CASES),
                               (TEXT_CODECS, CODEC_CASES), (TEXT_FILES, FILE_CASES)):
    SOURCES.update(dict.fromkeys(workload_cases, source))


def run(command, cwd, env):
    start = time.perf_counter()
    result = subprocess.run(command, cwd=cwd, env=env, text=True, capture_output=True,
                            timeout=600, check=True)
    return {"wall_seconds": time.perf_counter() - start,
            "stdout": result.stdout, "stderr": result.stderr}


def timed(record, expected):
    fields = record["stdout"].split()
    if len(fields) != 2 or fields[0] != expected:
        raise ValueError(f"checksum/output mismatch: {record['stdout']!r}, expected {expected}")
    elapsed = float(fields[1])
    if not 0.0 < elapsed < float("inf"):
        raise ValueError("invalid in-process time")
    return {**record, "kernel_seconds": elapsed}


def gc_record(record, expected):
    result = timed(record, expected)
    rows = re.findall(r"^gc: (\d+) collections, ([0-9.]+) ms; heap peak ([0-9.]+) MiB; live ([0-9.]+) MiB at the last$",
                      result["stderr"], re.M)
    if len(rows) != 1:
        raise ValueError("expected exactly one AOT program GC summary")
    collections, milliseconds, peak, live = rows[0]
    result["managed_heap"] = {"collections": int(collections), "collection_ms": float(milliseconds),
                              "peak_mib_rounded": float(peak), "live_mib_rounded": float(live)}
    return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metadata(root, compiler, env):
    paths = [root / "pystachy.py", root / "runtime.c", root / "runtime.py"]
    paths += sorted((root / "runtime_py").glob("*.py"))
    paths += sorted((root / "src").rglob("*.py"))
    return {"commit": run(["git", "rev-parse", "HEAD"], root, env)["stdout"].strip(),
            "status": run(["git", "status", "--porcelain"], root, env)["stdout"],
            "compiler_sha256": digest(compiler),
            "source_sha256": {str(p.relative_to(root)): digest(p) for p in paths}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True, help="baseline repository with ./pystachy")
    parser.add_argument("--after", type=Path, required=True, help="candidate repository with ./pystachy")
    parser.add_argument("--pairs", type=int, default=7)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--cases", nargs="+", choices=COUNTS, default=list(COUNTS))
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    if args.pairs < 1 or not 0.0 < args.scale < float("inf"):
        parser.error("pairs and scale must be positive")
    if not os.environ.get("PYSTACHY_LLVM"):
        parser.error("set PYSTACHY_LLVM to the matching LLVM toolchain's bin directory")
    # Fail closed even if metadata discovery, the first build or the oracle fails.
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps({"complete": False, "stage": "initializing"}) + "\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
    env["PYSTACHY_LLVM"] = str(Path(os.environ["PYSTACHY_LLVM"]).expanduser().resolve())
    roots = {"before": args.before.resolve(), "after": args.after.resolve()}
    compilers = {label: root / "pystachy" for label, root in roots.items()}
    report = {"complete": False, "requested_cases": args.cases, "load_average_at_start": os.getloadavg(),
              "platform": platform.platform(), "python": sys.version,
              "affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
              "workload_sha256": {path.name: digest(path) for path in sorted({SOURCES[case] for case in args.cases})},
              "pairs": args.pairs,
              "environment": {k: v for k, v in env.items() if k.startswith("PYSTACHY_")},
              "sources": {label: metadata(root, compilers[label], env) for label, root in roots.items()},
              "cases": {}}
    llvm = Path(env["PYSTACHY_LLVM"])
    report["llvm"] = run([str(llvm / "clang"), "--version"], roots["after"], env)["stdout"]
    # Compilation and cache warmup precede all measured pairs. Run serially on a
    # pinned CPU (taskset); never overlap this controller with native builds.
    with tempfile.TemporaryDirectory(prefix="runtime-subset-") as scratch:
        executables = {}
        for label, root in roots.items():
            report["sources"][label]["aot_build"] = {}
            report["sources"][label]["executable_bytes"] = {}
            for source in sorted({SOURCES[case] for case in args.cases}):
                exe = Path(scratch) / f"{label}-{source.stem}"
                build = run([str(compilers[label]), "build", str(source), "-o", str(exe)], root, env)
                report["sources"][label]["aot_build"][source.name] = build
                report["sources"][label]["executable_bytes"][source.name] = exe.stat().st_size
                executables[label, source] = exe
        for case in args.cases:
            source = SOURCES[case]
            count = max(1, int(COUNTS[case] * args.scale))
            params = [case, str(count)]
            oracle = run([sys.executable, str(source), *params], roots["after"], env)
            expected = oracle["stdout"].split()[0]
            timed(oracle, expected)
            results = {"count": count, "checksum": expected, "cpython": oracle, "modes": {}}
            for mode in ("aot", "jit"):
                commands = {label: ([str(executables[label, source])] if mode == "aot" else
                                    [str(compilers[label]), "run", str(source)]) + params
                            for label in roots}
                for label in roots:
                    timed(run(commands[label], roots[label], env), expected)
                pairs = []
                for repeat in range(args.pairs):
                    pair = {}
                    for label in (["before", "after"] if repeat % 2 == 0 else ["after", "before"]):
                        pair[label] = timed(run(commands[label], roots[label], env), expected)
                    pair["ratio"] = pair["after"]["kernel_seconds"] / pair["before"]["kernel_seconds"]
                    pairs.append(pair)
                results["modes"][mode] = {"pairs": pairs,
                                          "median_ratio_after_over_before": statistics.median(p["ratio"] for p in pairs)}
            results["gc"] = {label: gc_record(run([str(executables[label, source]), *params], root,
                                                    {**env, "PYSTACHY_GC": "stats"}), expected)
                             for label, root in roots.items()}
            report["cases"][case] = results
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(report, indent=2) + "\n")
            print(case, {m: r["median_ratio_after_over_before"] for m, r in results["modes"].items()}, flush=True)
        report["complete"] = True
        args.json.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
