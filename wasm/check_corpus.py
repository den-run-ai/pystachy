"""Compare the corpus in tests/run.sh's Wasm modes with wasm/known_differences.txt (wasm/README.md).

usage: python3 wasm/check_corpus.py [--compiler CMD] [--modes "wasm wasm-tir"]
                                  [--log FILE [--routes FILE]] [--shard I/N | PROGRAM...]

Runs tests/run.sh CMD MODES PROGRAM... (default: ./pystachy, both modes and every
tests/programs/AREA/*.py, or with --shard the programs of tools/shard_cases.sh's shard I of N) and
reads its FAIL lines; with --log, reads the report that such a run already wrote. Exits 1 when a
program differs from CPython in a mode that known_differences.txt does not name for it, or when
the direct emitter refused one in wasm-tir mode (the route that WASM_TIR_LOG records, which
--routes reads for --log): tests/run.sh then builds it through LLVM, which code mode lacks.
Entries whose programs now match are listed, and the exit status stays 0, so a fix can land
before its entry goes. Exits 2 when the list is malformed or names a program the corpus lacks,
or when the report or required wasm-tir routes are incomplete or inconsistent.
"""
import argparse
import glob
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KNOWN = os.path.join(ROOT, "wasm", "known_differences.txt")
MODES = ("wasm", "wasm-tir")
REASONS = ("errno", "dev-full", "process", "descriptors", "enosys", "signal", "select", "thread",
           "closed-stdio", "gc", "libm", "platform", "unexplained")
FAIL = re.compile(r"^FAIL (\S+) \((\S+)\)$")
SUMMARY = re.compile(r"([0-9]+) passed, ([0-9]+) failed")
ROUTE = re.compile(r"(\S+) (?:emitted|refused: (\S.*))")


def known(text: str) -> dict:
    # {(program, mode): reason} of the list's text
    out = {}
    for n, line in enumerate(text.split("\n"), 1):
        words = line.split()
        if not words or line.startswith("#"):
            continue
        if len(words) < 2 or any(m not in MODES for m in words[2:]):
            raise ValueError(f"known_differences.txt:{n}: expected NAME REASON [MODE...]")
        if words[1] not in REASONS and not re.fullmatch(r"#[1-9][0-9]*", words[1]):
            raise ValueError(f"known_differences.txt:{n}: unknown reason {words[1]}")
        for mode in words[2:] or MODES:
            if (words[0], mode) in out:
                raise ValueError(f"known_differences.txt:{n}: {words[0]} ({mode}) is listed twice")
            out[(words[0], mode)] = words[1]
    return out


def failures(report: str, names: set, modes: list, status: int | None = None) -> dict:
    # tests/run.sh prints a failure per difference, then counts all modes and one
    # extra compiler check for each syntax_* program. A missing worker result,
    # import setup failure or other diagnostic cannot be a known difference.
    checks = {(name, mode) for name in names for mode in modes}
    checks.update((name, "check") for name in names if name.startswith("syntax_"))
    lines = report.splitlines()
    failed = {}
    current = None
    for index, line in enumerate(lines):
        if line.startswith("FAIL"):
            match = FAIL.fullmatch(line)
            if not match or match.groups() not in checks or match.groups() in failed:
                raise ValueError(f"invalid or duplicate result: {line}")
            current = match.groups()
            failed[current] = None
        elif line == "  build's stderr:":
            if current is None or failed[current] is not None or index + 1 >= len(lines):
                raise ValueError("unmatched build diagnostic")
            failed[current] = lines[index + 1]
    if len(lines) < 2 or lines[-2] != f"selected {len(names)} cases" or not SUMMARY.fullmatch(lines[-1]):
        raise ValueError(f"expected tests/run.sh summary for {len(names)} selected cases")
    if any(line.startswith("selected ") or SUMMARY.fullmatch(line) for line in lines[:-2]):
        raise ValueError("multiple tests/run.sh summaries")
    expected = f"{len(checks) - len(failed)} passed, {len(failed)} failed"
    if lines[-1] != expected:
        raise ValueError(f"expected {expected}, got {lines[-1]}")
    if status is not None and status != (1 if failed else 0):
        raise ValueError(f"tests/run.sh exited {status} with {len(failed)} reported failures")
    return failed


def eligible(programs: list, modes: list, expected: dict, failed: dict) -> list:
    # The native-only platform fixture fails in the frontend, before the
    # emitter can record a route. No other known difference excuses a build error.
    paths = {Path(p).stem: p for p in programs}
    selected = set(programs) if "wasm-tir" in modes else set()
    for (name, mode), diagnostic in failed.items():
        reason = expected.get((name, mode))
        if reason == "platform":
            source = re.escape(paths[name])
            if not re.match(rf"{source}:[0-9]+: error: module 'missing_platform_module' is not supported", diagnostic or ""):
                raise ValueError(f"missing platform rejection for {name} ({mode})")
            if mode == "wasm-tir":
                selected.remove(paths[name])
        elif reason and diagnostic is not None:
            raise ValueError(f"unexpected build failure for {name} ({mode}): {diagnostic}")
    return sorted(selected)


def refusals(routes: str, programs: list) -> list:
    # The route log is shared by parallel builds, so only the order may vary.
    missing = set(programs)
    refused = []
    for line in routes.splitlines():
        match = ROUTE.fullmatch(line)
        if not match or match[1] not in missing:
            raise ValueError(f"invalid, unexpected or duplicate route: {line}")
        missing.remove(match[1])
        if match[2]:
            refused.append(match.groups())
    if missing:
        raise ValueError(f"missing {len(missing)} wasm-tir routes, including {min(missing)}")
    return sorted(refused)


def compare(expected: dict, failed: dict, names: set, modes: list) -> tuple:
    # (failures the list lacks, entries of the programs and modes run that no longer fail)
    unexpected = sorted(f for f in failed if f not in expected)
    fixed = sorted(k for k in expected if k[0] in names and k[1] in modes and k not in failed)
    return unexpected, fixed


def corpus() -> list:
    return sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "tests", "programs", "*", "*.py")))


def shard(spec: str) -> list:
    # the programs among tools/shard_cases.sh's cases of shard I/N (the N shards partition the corpus)
    out = subprocess.run(["sh", "tools/shard_cases.sh", spec], cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True)
    return sorted(p for p in out.stdout.split("\n") if p.startswith("tests/programs/") and p.endswith(".py"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--compiler", default="./pystachy")
    ap.add_argument("--modes", default=" ".join(MODES))
    ap.add_argument("--log", help="a tests/run.sh report of these programs and modes")
    ap.add_argument("--routes", help="the same run's WASM_TIR_LOG, required with --log for wasm-tir")
    ap.add_argument("--shard", help="I/N: the programs of tools/shard_cases.sh's shard I of N")
    ap.add_argument("programs", nargs="*")
    args = ap.parse_args()
    modes = args.modes.split()
    if not modes or len(set(modes)) != len(modes) or any(m not in MODES for m in modes):
        ap.error(f"--modes takes {' and '.join(MODES)}, each at most once")
    if args.shard and args.programs:
        ap.error("--shard takes no programs")
    if args.routes and not args.log:
        ap.error("--routes reads the route log of the run that --log names")
    if args.log and "wasm-tir" in modes and not args.routes:
        ap.error("--log requires --routes in wasm-tir mode")
    try:
        all_programs = corpus()
        programs = args.programs or (shard(args.shard) if args.shard else all_programs)
        programs = [p.removeprefix("./") for p in programs]
        names = {Path(p).stem for p in programs}
        if not programs or len(names) != len(programs) or not set(programs).issubset(all_programs):
            raise ValueError("expected distinct tests/programs/AREA/*.py cases")
        expected = known(Path(KNOWN).read_text(encoding="utf-8"))
        missing = sorted({k[0] for k in expected} - {Path(p).stem for p in all_programs})
        if missing:
            raise ValueError(f"known_differences.txt names programs the corpus lacks: {' '.join(missing)}")
        status = None
        if args.log:
            report = Path(args.log).read_text(encoding="utf-8", errors="replace")
            routes = Path(args.routes).read_text(encoding="utf-8") if args.routes else ""
        else:
            with tempfile.TemporaryDirectory() as d:
                log = Path(d, "routes")
                log.touch()
                run = subprocess.run(["sh", "tests/run.sh", args.compiler, " ".join(modes)] + programs, cwd=ROOT,
                                     env=dict(os.environ, WASM_TIR_LOG=str(log)), stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, errors="replace")
                status, report = run.returncode, run.stdout
                sys.stdout.write(report)
                routes = log.read_text(encoding="utf-8")
        failed = failures(report, names, modes, status)
        refused = refusals(routes, eligible(programs, modes, expected, failed))
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        print(f"check_corpus: {e}", file=sys.stderr)
        return 2
    unexpected, fixed = compare(expected, failed, names, modes)
    for name, mode in fixed:
        print(f"now matches CPython: {name} ({mode}); remove its entry from wasm/known_differences.txt")
    for name, mode in unexpected:
        print(f"unexpected difference: {name} ({mode})")
    for program, reason in refused:
        print(f"refused by the direct emitter: {program}: {reason}")
    print(f"check_corpus: {len(unexpected)} unexpected, {len(fixed)} listed now match, {len(refused)} refused")
    return 1 if unexpected or refused else 0


if __name__ == "__main__":
    sys.exit(main())
