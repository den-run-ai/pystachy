#!/usr/bin/env python3
"""Run unit-test modules side by side, each as `python3 -m unittest discover -s DIR -p MODULE` runs it.

CI's runtime controls were one unittest process for every tools/test_runtime_*.py module (108
tests in 214 s on PR run 52829965355, one CPU busy of four), most of it test_runtime_c_cache.py.
Each module that a PATTERN names, and no --exclude does, runs here in a process of its own, at most
JOBS at once, in the order of their names; each module's output is printed whole, in that order,
once all have ended, then a summary line. Exits 1 when a module fails, when a PATTERN names none,
or when none is left to run; 2 on a usage error. TERM or Ctrl-C ends every module's process group.

usage: python3 tools/run_test_modules.py [--jobs N] [--start-dir DIR] [--exclude NAME]... PATTERN...
  --jobs N        at most N modules at once (default: PYSTACHY_JOBS, else the CPUs; at most 4)
  --start-dir DIR the modules' directory, as unittest's -s (default tools)
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading

MAX_JOBS = 4
RUNNING = {}
LOCK = threading.Lock()


def jobs_default():
    value = os.environ.get("PYSTACHY_JOBS", "")
    count = int(value) if value.isdigit() and int(value) > 0 else (os.cpu_count() or 1)
    return min(count, MAX_JOBS)


def modules(directory, patterns, excluded):
    """The module file names in DIRECTORY that PATTERNS name, without EXCLUDED, in name order."""
    found, empty = set(), []
    for pattern in patterns:
        names = {path.name for path in Path(directory).glob(pattern) if path.is_file()}
        if not names:
            empty.append(pattern)
        found |= names
    return sorted(found - set(excluded)), empty


def run(name, directory, output):
    """Run one module's tests, its output to OUTPUT; its exit status (negative for a signal)."""
    with open(output, "wb") as stream:
        process = subprocess.Popen([sys.executable, "-m", "unittest", "discover", "-s", directory, "-p", name],
                                   stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        with LOCK:
            RUNNING[name] = process
        status = process.wait()
        with LOCK:
            RUNNING.pop(name, None)
    return status


def stop(signum, _frame):
    with LOCK:
        for process in RUNNING.values():
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    raise SystemExit(128 + signum)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--jobs", type=int, default=jobs_default())
    parser.add_argument("--start-dir", default="tools")
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("patterns", nargs="+")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("--jobs must be a positive number")
    names, empty = modules(args.start_dir, args.patterns, args.exclude)
    for pattern in empty:
        print(f"run_test_modules: no module matches {pattern}", file=sys.stderr)
    if not names:
        print("run_test_modules: no module to run", file=sys.stderr)
        return 1
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    with tempfile.TemporaryDirectory(prefix="pystachy-test-modules-") as temp:
        outputs = {name: os.path.join(temp, name + ".log") for name in names}
        with ThreadPoolExecutor(max_workers=min(args.jobs, MAX_JOBS)) as pool:
            statuses = dict(zip(names, pool.map(lambda name: run(name, args.start_dir, outputs[name]), names)))
        failed = [name for name in names if statuses[name] != 0]
        for name in names:
            sys.stdout.write(f"== {name}: {'ok' if statuses[name] == 0 else f'FAILED (exit {statuses[name]})'}\n")
            sys.stdout.write(Path(outputs[name]).read_text(errors="replace"))
    print(f"{len(names)} modules, {len(failed)} failed" + (": " + " ".join(failed) if failed else ""))
    return 1 if failed or empty else 0


if __name__ == "__main__":
    sys.exit(main())
