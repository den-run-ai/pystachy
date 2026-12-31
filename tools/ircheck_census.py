"""Count the typed-IR check's warnings over programs, as each pragma variant compiles them.

  python3 tools/ircheck_census.py [--compiler ./pystachy] [--variants plain,dynamic-any,python-int]
                                  [--jobs N] [--json OUT.json] PROGRAM.py ...

Compiles each program with `ir`, from the repository root as tools/check_ir.sh does, in the IR
check's warning mode (PYSTACHY_IRCHECK=warn, which verifies as the default does and makes a
proof that fails a warning instead of the default's error), once for each variant:
plain is the program as it is, and dynamic-any or python-int puts `# pystachy: <variant>` first,
in a copy beside the program (its imports resolve as the program's do; NAME.path sets the import
path, through tests/prepare_path.sh). Prints, for each variant, how many programs compile without a
warning (ok), compile with one (warn), are rejected (reject) or end otherwise (crash), and the
warnings by kind: the check's message with value, slot, block and function names left out, so that one
cause counts once for each program it shows in. --json writes each program's result.

The counts measure where the proofs fail on compiled code, not whether the code is wrong: a warning
is a read that no proof covers (docs/typed-ir.md#validation). Compare two compilers' censuses, as
for issue #2277, by running this with each --compiler on the same programs.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
VARIANTS = ("plain", "dynamic-any", "python-int")
WARNING = re.compile(r"^pystachy: warning: internal check failed in (@\S+) \(block (\S+): (.*?)\); the compiled program may misbehave")
NAMES = re.compile(r"%t\d+|%[A-Za-z_][\w.]*\.\d+")
CODING = re.compile(rb"^[ \t\f]*#.*?coding[:=]")


def variant_source(data: bytes, variant: str) -> bytes:
    """The program's bytes as variant compiles them: plain as they are, another with its pragma
    among the leading comments, after a first line that is a shebang or a coding declaration and a
    second that is one (which must stay on the first two lines), as the source's own bytes."""
    if variant == "plain":
        return data
    lines = data.splitlines(keepends=True)
    at = 0
    while at < 2 and at < len(lines) and (lines[at].startswith(b"#!") and at == 0 or CODING.match(lines[at])):
        at += 1
    return b"".join(lines[:at]) + f"# pystachy: {variant}\n".encode() + b"".join(lines[at:])


def warning_kinds(stderr: str) -> list[str]:
    """Each warning of the IR check in a compiler's stderr, as its kind: the message with the values
    and slots it names written %, so that the same cause in two functions is one kind."""
    kinds = []
    for line in stderr.splitlines():
        found = WARNING.match(line)
        if found:
            kinds.append(NAMES.sub("%", found.group(3)))
    return kinds


def outcome(status: int, stderr: str) -> tuple[str, list[str]]:
    """A compilation's state (ok, warn, reject or crash) and its warnings' kinds."""
    kinds = warning_kinds(stderr)
    if status == 0:
        return ("warn" if kinds else "ok"), kinds
    if status == 1 and re.search(r"\.py:\d+: error:", stderr):
        return "reject", kinds
    return "crash", kinds


def summary(results: list[dict]) -> dict:
    """For each variant: the programs in each state, and how many programs show each warning kind."""
    out: dict = {}
    for r in results:
        v = out.setdefault(r["variant"], {"states": Counter(), "kinds": Counter()})
        v["states"][r["state"]] += 1
        for kind in sorted(set(r["warnings"])):
            v["kinds"][kind] += 1
    return out


def compile_variant(compiler: str, program: Path, variant: str, timeout: int) -> dict:
    env = {k: v for k, v in os.environ.items() if k != "PYSTACHY_IRCHECK"}
    env["PYSTACHY_IRCHECK"] = "warn"  # (a finding warns, and the compilation goes on to its end)
    work = tempfile.mkdtemp(prefix="pystachy-census-")
    try:
        path_file = program.with_suffix(".path")
        if path_file.exists():
            prepared = subprocess.run(["sh", "tests/prepare_path.sh", str(program), work], cwd=ROOT,
                                      capture_output=True, text=True, check=False)
            if prepared.returncode != 0:
                return {"program": str(program), "variant": variant, "state": "crash", "warnings": [], "detail": "cannot prepare import path"}
            env["PYSTACHY_PATH"] = prepared.stdout.strip()
        source = program
        copy = ""
        try:
            if variant != "plain":
                fd, copy = tempfile.mkstemp(prefix=".census-", suffix=".py", dir=program.parent)
                with os.fdopen(fd, "wb") as f:
                    f.write(variant_source(program.read_bytes(), variant))
                source = Path(copy)
            done = subprocess.run([compiler, "ir", str(source), "-o", os.devnull], cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, errors="replace", timeout=timeout, check=False)
            status, stderr = done.returncode, done.stderr
        except subprocess.TimeoutExpired:
            status, stderr = -1, "timed out"
        finally:
            if copy:
                os.unlink(copy)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    state, kinds = outcome(status, stderr)
    return {"program": str(program), "variant": variant, "state": state, "warnings": kinds}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("programs", nargs="+", type=Path)
    parser.add_argument("--compiler", default=str(ROOT / "pystachy"))
    parser.add_argument("--variants", default=",".join(VARIANTS))
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    variants = [v for v in args.variants.split(",") if v]
    if any(v not in VARIANTS for v in variants):
        parser.error(f"--variants takes {', '.join(VARIANTS)}")
    compiler = str(Path(args.compiler).resolve()) if os.sep in args.compiler else args.compiler
    work = [(p.resolve(), v) for p in args.programs for v in variants]
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        results = list(pool.map(lambda item: compile_variant(compiler, item[0], item[1], args.timeout), work))
    for variant, v in summary(results).items():
        states = ", ".join(f"{s} {v['states'][s]}" for s in ("ok", "warn", "reject", "crash"))
        print(f"{variant}: {sum(v['states'].values())} programs: {states}")
        for kind, n in v["kinds"].most_common():
            print(f"  {n:5d}  {kind}")
    if args.json:
        args.json.write_text(json.dumps(results, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
