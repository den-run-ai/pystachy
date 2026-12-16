"""Replay #1924's three failures in fresh JIT processes, normally and under program GC stress."""
import argparse
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
CASES = ("exceptions/exc_class_odd", "upstream/upstream_tuple_seq", "classes/builtin_list_attrs")


def check_run(result, expected, error):
    # An exit status alone misses #1924: exc_class_odd ends in an uncaught exception even
    # on CPython. Compare the whole JIT stderr so an internal error cannot go unnoticed.
    stages, messages = [], []
    for line in result.stderr.splitlines(keepends=True):
        if line.startswith(b"pystachy-timing\t"):
            stages.append(line.split(b"\t")[1])
        else:
            messages.append(line)
    runners = [name for name in stages if name.startswith(b"program.jit_runner.")]
    if runners != [b"program.jit_runner.lljit"] or b"program.jit_codegen" not in stages:
        return f"missing LLJIT execution, runners={runners!r}\n{result.stderr.decode(errors='replace')}"
    actual = result.stdout + f"[exit {result.returncode}]\n".encode()
    if actual != expected or b"".join(messages) != error:
        return f"got {actual!r} and stderr {b''.join(messages)!r}, expected {expected!r} and {error!r}"
    return ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default="./pystachy")
    parser.add_argument("--rounds", type=int, default=16, help="runs per program and GC setting")
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive")
    compiler = shlex.split(args.compiler)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_") or k == "PYSTACHY_LLVM"}
    env.update(PYSTACHY_HOME=str(ROOT), PYSTACHY_PROGRAM_CACHE="0", PYSTACHY_TIMING="1")
    failures = 0
    for case in CASES:
        source = ROOT / "tests/programs" / (case + ".py")
        expected = source.with_suffix(".out").read_bytes()
        err = source.with_suffix(".err")
        error = err.read_bytes() if err.exists() else b""
        for stress in (False, True):
            label = f"{platform.machine()} {case} GC stress={stress}"
            chosen = env | {"PYSTACHY_GC_STRESS_PROGRAM": "1"} if stress else env
            failed = 0
            for trial in range(1, args.rounds + 1):
                result = subprocess.run([*compiler, "run", str(source), "a1", "a2"], cwd=ROOT, env=chosen,
                                        stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
                problem = check_run(result, expected, error)
                if problem:
                    if not failed:
                        print(f"{label} trial {trial}: {problem}", file=sys.stderr)
                    failed += 1
            print(f"{label}: {failed}/{args.rounds} failed", flush=True)
            failures += failed
    return int(failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
