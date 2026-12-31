"""Run Lint's hosted control suites, make targets and tool tasks at once from the repository root.

Each suite or task is mostly one CPython process. --jobs bounds how many run at once, so the
remaining tasks fill CPUs that the longest suites leave idle (#1525). Commands start in order:
make targets, then the two suites, then each --task (a bash -e script), longest first.
--split PATTERN=A,B runs suite PATTERN as two processes, A's modules and B's, once both together
name exactly PATTERN's modules in tools/, each once: the longest suite no longer bounds the step.
"""

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time


def signal_groups(processes, signum):
    for process in processes:
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            pass


def stop(processes):
    running = [process for process in processes if process.returncode is None]
    # Let unittest finally blocks clean up their own fixtures first. Unlike a
    # shell background job, Popen preserves Python's normal SIGINT disposition.
    signal_groups(running, signal.SIGINT)
    deadline = time.monotonic() + 1
    while any(process.poll() is None for process in running) and time.monotonic() < deadline:
        time.sleep(.01)
    # A suite can exit before its children; finish every group we interrupted.
    signal_groups(running, signal.SIGKILL)
    for process in running:
        process.wait(timeout=5)


def split_patterns(pattern, halves, directory="tools"):
    """HALVES, two patterns whose modules in DIRECTORY are exactly PATTERN's, each in one of them."""
    if len(halves) != 2 or not all(halves):
        raise ValueError(f"--split {pattern} needs two patterns")
    named = [{path.name for path in Path(directory).glob(half) if path.is_file()} for half in halves]
    whole = {path.name for path in Path(directory).glob(pattern) if path.is_file()}
    if not whole or named[0] & named[1] or named[0] | named[1] != whole:
        raise ValueError(f"--split {pattern}: {' and '.join(halves)} must name its modules, each once "
                         f"(left out: {sorted(whole - named[0] - named[1])}, both: {sorted(named[0] & named[1])}, "
                         f"others: {sorted((named[0] | named[1]) - whole)})")
    return list(halves)


def suite_commands(patterns, make_targets=(), tasks=(), splits=None):
    if len(patterns) != 2:
        raise ValueError("Lint requires exactly two hosted control suites")
    splits = splits or {}
    if set(splits) - set(patterns):
        raise ValueError("--split names a suite Lint does not run")
    commands = [["make", *make_targets]] if make_targets else []
    commands += [[sys.executable, "-m", "unittest", "discover", "-s", "tools", "-p", part]
                 for pattern in patterns
                 for part in (split_patterns(pattern, splits[pattern]) if pattern in splits else [pattern])]
    for task in tasks:
        if not task.strip():
            raise ValueError("a Lint task must name a command")
        commands.append(["bash", "-e", "-c", task])
    return commands


def label(command):
    text = command[-1] if command[:3] == ["bash", "-e", "-c"] else " ".join(command)
    first = text.strip().splitlines()[0]
    return first if len(first) <= 100 else first[:97] + "..."


def report(text):
    print("lint_controls: " + text, file=sys.stderr, flush=True)


def run_controls(patterns, make_targets=(), tasks=(), jobs=0, splits=None):
    commands = suite_commands(patterns, make_targets, tasks, splits)
    if jobs < 0:
        raise ValueError("--jobs must not be negative")
    limit = jobs or len(commands)
    cancelled = 0

    def cancel(signum, _frame):
        nonlocal cancelled
        if not cancelled:
            cancelled = 128 + signum

    previous = {}
    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous[signum] = signal.signal(signum, cancel)
        with tempfile.TemporaryDirectory(prefix="lint-controls-") as directory, ExitStack() as stack:
            processes, logs, started, finished = [], [], [], set()
            try:
                while not cancelled:
                    # Count only unreaped processes, so a finished suite frees its slot.
                    active = sum(process.poll() is None for process in processes)
                    for index, process in enumerate(processes):
                        if index not in finished and process.returncode is not None:
                            finished.add(index)
                            outcome = "passed" if process.returncode == 0 else f"FAILED ({process.returncode})"
                            report(f"{outcome} in {time.monotonic() - started[index]:.1f}s: "
                                   f"{label(commands[index])}")
                    if len(processes) < len(commands) and active < limit:
                        path = Path(directory) / f"{len(processes)}.log"
                        output = stack.enter_context(path.open("w"))
                        logs.append(path)
                        started.append(time.monotonic())
                        process = subprocess.Popen(
                            commands[len(processes)], stdin=subprocess.DEVNULL, stdout=output,
                            stderr=subprocess.STDOUT, start_new_session=True,
                        )
                        # Signal handlers must not raise between launch and registration.
                        processes.append(process)
                        continue
                    if len(finished) == len(commands):
                        break
                    time.sleep(.05)
            finally:
                stop(processes)
                for path in logs:
                    with path.open() as output:
                        shutil.copyfileobj(output, sys.stdout)
                sys.stdout.flush()
            failed = [label(commands[index]) for index, process in enumerate(processes) if process.returncode]
            for name in failed:
                report("failed: " + name)
            status = next((process.returncode for process in processes if process.returncode), 0)
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)
    return cancelled or (128 - status if status < 0 else status)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--make", default="", metavar="TARGETS",
                        help="space-separated make targets to run beside the two suites")
    parser.add_argument("--task", action="append", default=[], metavar="SCRIPT",
                        help="a bash -e script to run after the suites start; repeatable")
    parser.add_argument("--jobs", type=int, default=0,
                        help="at most this many commands at once (default: all of them)")
    parser.add_argument("--split", action="append", default=[], metavar="PATTERN=A,B",
                        help="run suite PATTERN as A's modules and B's, which must be exactly its own")
    parser.add_argument("patterns", nargs=2)
    arguments = parser.parse_args()
    splits = {}
    for item in arguments.split:
        pattern, _, halves = item.partition("=")
        if not halves or pattern in splits:
            parser.error(f"--split takes PATTERN=A,B once a suite: {item}")
        splits[pattern] = halves.split(",")
    try:
        suite_commands(arguments.patterns, arguments.make.split(), arguments.task, splits)
    except ValueError as error:
        parser.error(str(error))
    return run_controls(arguments.patterns, arguments.make.split(), arguments.task, arguments.jobs, splits)


if __name__ == "__main__":
    raise SystemExit(main())
