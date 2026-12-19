#!/usr/bin/env python3
"""Name what made the compiler start a program's type inference again.

Each restart (diagnostics.Rejoin or a subclass) runs every frontend phase on the
whole program again (on the program as loaded, which the driver reuses unless a
trial failed), so a variable that holds two types can double a program's compile
time. Where the restart changes nothing that prepare's normalizing read, the next
attempt is a round from mark A (driver.compile_program): it skips normalizing and
runs admission, declarations and every body again. Both are attempts; a restart
that the next attempt took as a round is marked "round". A load that keeps
optional-import handlers (diagnostics.NeedHandlers) loads again within its attempt
(driver.load_program): no restart, but the summary counts the programs that keep
some. The bootstrap requires the compiler's own source to compile in one attempt
(tools/self_compile_once.sh); run this under CPython to list each restart's kind,
the error that raised it and the joins it found.

usage: python3 tools/inference_restarts.py [PROGRAM.py]   (default: pystachy.py)
Exits 0 when the program compiled in one attempt, 1 when it needed more.

A corpus record (#1804) keeps, for each program, every restart's cause and what
it added, and the state its last attempt compiled with: the joins it was given as
hints, the specializations it declined, the narrowings it wanted, the class
hierarchies it admitted and its class-box, exception-handling and
optional-import choices. That final state is what one inference pass must find.

  --record OUT.json [FILE.py ...]   record FILEs (default: pystachy.py and
                                    tests/programs/*/*.py), --jobs at a time
  --compare BASE.json HEAD.json     list programs whose attempts or final state
                                    changed; exits 1 if one needs more attempts
  --summary REC.json                count restarts and rounds from mark A by cause, and
                                    their share of time
  --oracle OUT.json [FILE.py ...]   compile each FILE that restarts once more, in one attempt from
                                    the facts its last attempt compiled with (driver.Facts), and
                                    compare the IR, or for a FILE rejected after a restart its
                                    status and messages; both with the IR checked
                                    (PYSTACHY_IRCHECK=1); exits 1 if one differs, needs more
                                    attempts or was not compared. --counts FILE.json writes
                                    the totals, which tests/verify.sh's backout groups record
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.pystachy_compiler import diagnostics, driver  # noqa: E402
from src.pystachy_compiler.gen import Gen  # noqa: E402

# Each restart's cause, tested in the driver's order (driver.compile_program)
CAUSES = [
    (diagnostics.NeedHierarchy, "hierarchy"),
    (diagnostics.ClassBoxes, "class-boxes"),
    (diagnostics.NeedSelectors, "selectors"),
    (diagnostics.NeedFactories, "factories"),
]


def cause(gen, retry):
    """The driver's reason to compile again after RETRY ended GEN's attempt."""
    for kind, name in CAUSES:
        if isinstance(retry, kind):
            return name
    if any(key not in gen.xnot for key in gen.newx) or gen.declined_here > 0:
        return "decline"
    if any(key not in gen.xwant for key in gen.newwant) or gen.wanted_here > 0:
        return "narrowing"
    if len(gen.newhints) > 0:
        return "join"
    return "other"


def first_read(gen, key):
    """Where GEN's pass first read join KEY, alone or by a prefix scan (Gen.hint): its stage and
    the function being compiled, or "" where it never did."""
    best, where = -1, ""
    if key in gen.hintread:
        best, where = gen.hintread[key], gen.hintwhere.get(key, "")
    for prefix, at in gen.hintscan.items():
        if key.startswith(prefix) and (best < 0 or at < best):
            best, where = at, gen.hintwhere.get(prefix + "*", "")
    return where


def restart(gen, retry, error, admitted):
    """What GEN's attempt found before RETRY ended it (ERROR: the diagnostic's place and text;
    ADMITTED: the class hierarchies admitted before the attempt)."""
    return {
        "cause": cause(gen, retry),
        "kind": type(retry).__name__,
        "stage": gen.pipeline.active,
        "error": f"{error[0]}: {error[1]}" if error else "",
        "joins": {key: gen.newhints[key] for key in sorted(gen.newhints)},
        # (each join's first read, and each compiled function that found joins: "in" where it
        # made the first read of every one, so that compiling it again with them would do)
        "first_reads": {key: first_read(gen, key) for key in sorted(gen.newhints)},
        "spans": list(gen.joinspans),
        "declines": sorted(gen.newx),
        "narrowings": sorted(gen.newwant),
        "class_boxes": sorted(gen.clsused),
        "hierarchies": sorted(key for key in gen.hierarchies if key not in admitted),
    }


def final_state(gen, loader):
    """The choices GEN's attempt compiled with: what the restarts before it left it."""
    return {
        "joins": {key: gen.hints[key] for key in sorted(gen.hints)},
        "declines": sorted(gen.xnot),
        "narrowings": sorted(gen.xwant),
        "hierarchies": sorted(gen.hierarchies),
        "templates": sorted(gen.tlate),
        "class_boxes": sorted(gen.clsany),
        "selectors": sorted(gen.selectors),
        "factories": sorted(gen.anyctors),
        "eh": gen.eh,
        "handlers": sorted(loader.keeps) if loader is not None else [],
    }


def rounds_of(result):
    """The restarts of RESULT (a program's record) that the next attempt took as a round from mark A."""
    return [found for found in result.get("restarts", []) if found.get("round", False)]


def describe(found):
    """The lines that name one restart, as the single-program report prints them."""
    if "trial" in found:
        return [found["trial"]]
    lines = [found["kind"] + (f" after {found['error']}" if found["error"] else "")]
    lines += [f"  join {key}: {value}" for key, value in found["joins"].items()]
    lines += [f"  without {key}" for key in found["declines"]]
    lines += [f"  narrowing {key}" for key in found["narrowings"]]
    lines += [f"  class boxes of file {key}" for key in found["class_boxes"]]
    return lines


REPLAYED: list[int] = []  # (each attempt's Gen.joinreplays, in order: observe)


def observe(compile_it):
    """Run COMPILE_IT (one compilation through driver.compile_program); return each restart, the
    state of its last attempt, the seconds each attempt took and the exit status."""
    found = []
    starts = []
    loading = []
    error = []
    last = {}
    loaders = []
    admitted = {}
    named = []  # (an attempt admitted hierarchies before any body compiled: the passes after it are a trial)
    program = Gen.program
    err = Gen.err
    load = driver.Loader.program

    def observed_err(gen, msg, marks=None):
        try:
            return err(gen, msg, marks)
        except diagnostics.Rejoin as retry:
            # (named only if this very exception ends the attempt: dynamic.py catches some)
            error[:] = [retry, diagnostics.where(gen.line), msg]
            raise

    def observed_program(gen, mods):
        # (an attempt starts at its load, where it loads the program, else at this call)
        starts.append(loading[0] if loading else time.perf_counter())
        if not loading and getattr(gen, "normal", None) is not None and found:
            # (the driver gave this attempt the mark of the one before: a round from mark A)
            found[-1]["round"] = True
        loading.clear()
        error.clear()
        # (the hierarchies admitted before this attempt: the driver's dict, which Gen adds to)
        admitted.clear()
        admitted.update(gen.hierarchies)
        try:
            result = program(gen, mods)
        except diagnostics.Rejoin as retry:
            found.append(restart(gen, retry, error[1:] if error and error[0] is retry else [], admitted))
            if gen.admitted_named:
                named[:] = [True]
            REPLAYED.append(gen.joinreplays)
            raise
        except BaseException as failure:
            if diagnostics.TRIAL and not isinstance(failure, SystemExit) and named:
                # (a pass with admit_named_hierarchies' hierarchies failed: the driver starts again
                # without them, undoing them before any handlers trial)
                named.clear()
                found.append({"cause": "admission-failed",
                              "trial": f"{type(failure).__name__} with hierarchies admitted before any body compiled"})
            elif diagnostics.TRIAL and not isinstance(failure, SystemExit):
                # (a pass that kept optional imports' handlers failed: the driver starts again without)
                found.append({"cause": "handlers-failed",
                              "trial": f"{type(failure).__name__} while keeping optional-import handlers"})
            else:
                last.update(final_state(gen, loaders[-1] if loaders else None))
            raise
        if named and diagnostics.TRIAL and (gen.declined_here > 0 or gen.wanted_here > 0 or len(gen.newx) > 0):
            # (the attempt declined where admitted hierarchies may have made it fail: the driver
            # starts again without them)
            named.clear()
            found.append({"cause": "admission-failed", "trial": "declined with hierarchies admitted before any body compiled"})
        else:
            last.update(final_state(gen, loaders[-1] if loaders else None))
        REPLAYED.append(gen.joinreplays)
        return result

    def observed_load(loader, filename, code):
        if not loading:
            loading[:] = [time.perf_counter()]  # (an attempt starts at its first load: load_program)
        loaders.append(loader)
        try:
            return load(loader, filename, code)
        except diagnostics.NeedHandlers:
            raise  # (loaded again keeping them, in the same attempt)
        except BaseException:
            loading.clear()
            raise

    Gen.program, Gen.err, driver.Loader.program = observed_program, observed_err, observed_load
    status = 0
    try:
        compile_it()
    except SystemExit as stop:
        status = stop.code if isinstance(stop.code, int) else 1
    finally:
        Gen.program, Gen.err, driver.Loader.program = program, err, load
    ended = time.perf_counter()
    seconds = [round((starts[i + 1] if i + 1 < len(starts) else ended) - starts[i], 4) for i in range(len(starts))]
    return found, last, seconds, status


def restarts(path):
    """Compile PATH as `pystachy ir` does; return each restart's description, whether the next
    attempt was a round from mark A, and the attempts."""
    def compile_it():
        diagnostics.SRC = str(path)
        driver.compile_program(str(path), path.read_text(encoding="utf-8"),
                               driver.program_dirs(str(path), str(ROOT)), "")

    found, _, seconds, status = observe(compile_it)
    if status != 0:
        sys.exit(status)
    return [(describe(f), f.get("round", False)) for f in found], len(seconds)


def record_one(name):
    """NAME's record: `pystachy ir NAME` under the observer, its IR discarded."""
    with tempfile.TemporaryDirectory() as directory:
        def compile_it():
            sys.argv = [str(ROOT / "pystachy.py"), "ir", name, "-o", os.path.join(directory, "ir.ll")]
            driver.main()

        found, last, seconds, status = observe(compile_it)
    # (and the function bodies its attempts compiled again in place with the joins they found:
    # Gen.joins_again, which a restart would otherwise have taken)
    # (attempts counts every pass over the program, rounds from mark A included: mark_rounds)
    return {"status": status, "attempts": len(seconds), "seconds": seconds, "restarts": found, "final": last,
            "replays": sum(REPLAYED), "mark_rounds": len([f for f in found if f.get("round", False)])}


def corpus():
    return ["pystachy.py"] + sorted(str(p.relative_to(ROOT)) for p in ROOT.glob("tests/programs/*/*.py"))


def record_file(name, timeout):
    """NAME's record, compiled by a fresh interpreter with the import path the corpus gives it."""
    with tempfile.TemporaryDirectory() as directory:
        env = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
        env["PYSTACHY_IRCHECK"] = "0"
        if (ROOT / name).with_suffix(".path").exists():
            prepared = subprocess.run(["sh", "tests/prepare_path.sh", name, directory], cwd=ROOT,
                                      capture_output=True, text=True)
            if prepared.returncode != 0:
                return {"status": "unprepared", "attempts": 0, "error": prepared.stderr.strip()}
            env["PYSTACHY_PATH"] = prepared.stdout.strip()
        try:
            done = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--one", name], cwd=ROOT,
                                  env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "attempts": 0}
    if done.returncode != 0 or not done.stdout.startswith("{"):
        lines = done.stderr.strip().splitlines()
        return {"status": "crashed", "attempts": 0, "error": lines[-1] if lines else f"exit {done.returncode}"}
    result = json.loads(done.stdout)
    if result["status"] != 0:
        lines = [line for line in done.stderr.splitlines() if ": error: " in line]
        result["error"] = lines[-1] if lines else ""
    return result


def record(out, names, jobs, timeout):
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(lambda name: record_file(name, timeout), names))
    rec = dict(zip(names, results, strict=True))
    Path(out).write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    return rec


def summary(rec):
    """Lines that count REC's restarts from the start and its rounds from mark A by cause, and the
    share of compile time the attempts they ended took."""
    causes = {}
    rounds = {}
    restarted = 0
    total = 0.0
    discarded = 0.0
    missing = []
    kept = 0  # (programs loaded again to keep optional-import handlers: driver.load_program)
    for name, result in rec.items():
        if not isinstance(result["status"], int):
            missing.append(f"{name}: {result['status']} {result.get('error', '')}".rstrip())
            continue
        restarted += result["attempts"] > 1
        kept += len(result.get("final", {}).get("handlers", [])) > 0
        for found in result["restarts"]:
            causes[found["cause"]] = causes.get(found["cause"], 0) + 1
            if found.get("round", False):
                rounds[found["cause"]] = rounds.get(found["cause"], 0) + 1
        total += sum(result["seconds"])
        discarded += sum(result["seconds"][:-1])
    lines = [f"{len(rec)} programs, {restarted} restarted, {sum(causes.values())} restarts"]
    lines += [f"  {count:5} {name}" for name, count in sorted(causes.items(), key=lambda item: (-item[1], item[0]))]
    if rounds:
        # (a round skips normalizing alone: it runs admission, declarations and every body again)
        lines.append(f"of them {sum(rounds.values())} rounds from mark A, {sum(causes.values()) - sum(rounds.values())} from the start")
        lines += [f"  {count:5} {name}" for name, count in sorted(rounds.items(), key=lambda item: (-item[1], item[0]))]
    if kept > 0:
        lines.append(f"{kept} loaded again in their first attempt to keep optional-import handlers")
    if total > 0:
        lines.append(f"discarded attempts: {discarded:.1f} s of {total:.1f} s ({100 * discarded / total:.1f}%)")
    lines += [f"not recorded: {line}" for line in missing]
    return lines


def compare(base, head):
    """Lines naming programs whose attempts or final state differ, and whether one needs more."""
    lines = []
    worse = False
    for name in sorted(set(base) | set(head)):
        if name not in base or name not in head:
            lines.append(f"{name}: only in {'head' if name in head else 'base'}")
            continue
        old, new = base[name], head[name]
        if old["status"] != new["status"]:
            lines.append(f"{name}: status {old['status']} -> {new['status']}")
        if new["attempts"] > old["attempts"] and isinstance(new["status"], int):
            worse = True
            causes = ", ".join(found["cause"] for found in new["restarts"])
            lines.append(f"{name}: more attempts {old['attempts']} -> {new['attempts']} ({causes})")
        elif new["attempts"] < old["attempts"]:
            lines.append(f"{name}: fewer attempts {old['attempts']} -> {new['attempts']}")
        if len(rounds_of(old)) != len(rounds_of(new)):
            # (attempts that were restarts from the start and are rounds from mark A, or the reverse)
            lines.append(f"{name}: rounds from mark A {len(rounds_of(old))} -> {len(rounds_of(new))} of {new['attempts'] - 1} restarts")
        old_final, new_final = old.get("final", {}), new.get("final", {})
        changed = [key for key in sorted(set(old_final) | set(new_final)) if old_final.get(key) != new_final.get(key)]
        if changed:
            lines.append(f"{name}: final {', '.join(changed)} changed")
    return lines, worse


def facts_state(facts):
    """FACTS (driver.Facts) as JSON data, copied."""
    return json.loads(json.dumps(vars(facts)))


def seeded_facts(state, make):
    """The facts that STATE (facts_state) describes, of MAKE's class (driver.Facts)."""
    facts = make()
    for key, value in state.items():
        # (JSON keys are strings; a class-box file is an int index)
        setattr(facts, key, {int(k): v for k, v in value.items()} if key == "clsany" else value)
    return facts


def oracle_one(name, directory, seed):
    """Compile NAME as `pystachy ir` does, its IR to DIRECTORY; return its attempts and the facts
    its last attempt compiled with. With SEED (facts_state data), the first attempt compiles with
    those facts instead of none."""
    seen = []
    attempt_gen = driver.attempt_gen
    fresh = driver.Facts

    def observed_attempt_gen(facts, dirs, ext):
        seen.append(facts_state(facts))
        return attempt_gen(facts, dirs, ext)

    out = os.path.join(directory, "seeded.ll" if seed is not None else "inferred.ll")
    driver.attempt_gen = observed_attempt_gen
    if seed is not None:
        driver.Facts = lambda: seeded_facts(seed, fresh)
    status = 0
    try:
        sys.argv = [str(ROOT / "pystachy.py"), "ir", name, "-o", out]
        driver.main()
    except SystemExit as stop:
        status = stop.code if isinstance(stop.code, int) else 1
    finally:
        driver.attempt_gen, driver.Facts = attempt_gen, fresh
    return {"status": status, "attempts": len(seen), "facts": seen[-1] if seen else None}


def oracle_file(name, timeout):
    """Whether NAME, compiled once from the facts its inference ended with, gives what its attempts
    gave: the same IR, or where they rejected it the same status and messages. Each compilation is
    by a fresh interpreter, as record_file runs one, and checks the IR it builds (PYSTACHY_IRCHECK=1,
    as tests and verification compile)."""
    with tempfile.TemporaryDirectory() as directory:
        env = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
        env["PYSTACHY_IRCHECK"] = "1"
        if (ROOT / name).with_suffix(".path").exists():
            prepared = subprocess.run(["sh", "tests/prepare_path.sh", name, directory], cwd=ROOT,
                                      capture_output=True, text=True)
            if prepared.returncode != 0:
                return {"status": "unprepared", "error": prepared.stderr.strip()}
            env["PYSTACHY_PATH"] = prepared.stdout.strip()
        seed = os.path.join(directory, "seed.json")
        runs = []
        for seeded in [False, True]:
            command = [sys.executable, "-I", str(Path(__file__).resolve()), "--oracle-one", name, directory]
            if seeded:
                command.append(seed)
            try:
                done = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return {"status": "timeout"}
            if done.returncode != 0 or not done.stdout.startswith("{"):
                lines = done.stderr.strip().splitlines()
                return {"status": "crashed", "error": lines[-1] if lines else f"exit {done.returncode}"}
            run = json.loads(done.stdout)
            run["errors"] = [line for line in done.stderr.splitlines() if ": error: " in line]
            runs.append(run)
            if not seeded and run["attempts"] == 1:
                # (a program that compiles, or is rejected, in one attempt has nothing to compare)
                return {"status": run["status"], "attempts": run["attempts"]}
            if not seeded:
                Path(seed).write_text(json.dumps(run["facts"]))
        inferred, again = runs
        result = {"status": inferred["status"], "attempts": inferred["attempts"],
                  "seeded_attempts": again["attempts"], "seeded_status": again["status"], "facts": inferred["facts"]}
        if inferred["status"] != 0:
            # (rejected after a restart: rejected again from the facts, with the same messages)
            result["errors"], result["seeded_errors"] = inferred["errors"], again["errors"]
            result["same"] = again["status"] == inferred["status"] and again["errors"] == inferred["errors"]
        elif again["status"] != 0:
            result["same"] = False
        else:
            result["same"] = Path(directory, "inferred.ll").read_text() == Path(directory, "seeded.ll").read_text()
    return result


def oracle(out, names, jobs, timeout, counts=None):
    """Lines that say which of NAMES compile once, and to the same IR, from their final facts, and
    which of those rejected after a restart are rejected once from them with the same messages;
    with COUNTS, a file for the totals."""
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(lambda name: oracle_file(name, timeout), names))
    rec = dict(zip(names, results, strict=True))
    Path(out).write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    # (one whose compilation crashed or timed out was not compared, which fails the oracle)
    restarted = {name: result for name, result in rec.items() if result.get("attempts", 0) > 1}
    compiled = {name: result for name, result in restarted.items() if result["status"] == 0}
    rejected = {name: result for name, result in restarted.items() if result["status"] != 0}
    unfinished = {name: result for name, result in rec.items() if not isinstance(result["status"], int)}
    good = [name for name, result in restarted.items() if result["seeded_attempts"] == 1 and result["same"]]
    lines = [f"{len(rec)} programs, {len(restarted)} restarted"]
    lines.append(f"{len([name for name in good if name in compiled])} of {len(compiled)} compile once from their final facts to the same IR")
    lines.append(f"{len([name for name in good if name in rejected])} of {len(rejected)} rejected after a restart are "
                 "rejected once from their final facts with the same messages")
    for name, result in sorted(restarted.items()):
        if name not in good:
            what = "IR" if name in compiled else f"status {result['seeded_status']} and messages"
            lines.append(f"  {name}: {result['seeded_attempts']} attempts from its facts, "
                         f"{'same' if result['same'] else 'different'} {what}")
    lines += [f"not compared: {name}: {result['status']} {result.get('error', '')}".rstrip()
              for name, result in sorted(unfinished.items())]
    if counts is not None:
        Path(counts).write_text(json.dumps({"programs": len(rec), "restarted": len(restarted), "rejected": len(rejected),
                                            "same": len(good), "unfinished": len(unfinished)}) + "\n")
    return lines, len(good) < len(restarted) or len(unfinished) > 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("program", nargs="*")
    parser.add_argument("--one", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--record", metavar="OUT.json")
    parser.add_argument("--compare", nargs=2, metavar=("BASE.json", "HEAD.json"))
    parser.add_argument("--summary", metavar="REC.json")
    parser.add_argument("--oracle", metavar="OUT.json")
    parser.add_argument("--counts", metavar="COUNTS.json", help="with --oracle: its totals, as JSON")
    parser.add_argument("--oracle-one", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--timeout", type=int, default=900, help="seconds for each program")
    args = parser.parse_args(argv)
    if args.counts and not args.oracle:
        parser.error("--counts needs --oracle")
    # (the compiler recurses for each level of nesting, as driver.main allows)
    sys.setrecursionlimit(driver.MAXNEST * 40)
    if args.one:
        print(json.dumps(record_one(args.program[0])))
        return 0
    if args.oracle_one:
        seed = json.loads(Path(args.program[2]).read_text()) if len(args.program) > 2 else None
        print(json.dumps(oracle_one(args.program[0], args.program[1], seed)))
        return 0
    if args.oracle:
        lines, wrong = oracle(args.oracle, args.program or corpus(), args.jobs, args.timeout, args.counts)
        print("\n".join(lines))
        return 1 if wrong else 0
    if args.record:
        print("\n".join(summary(record(args.record, args.program or corpus(), args.jobs, args.timeout))))
        return 0
    if args.summary:
        print("\n".join(summary(json.loads(Path(args.summary).read_text()))))
        return 0
    if args.compare:
        base, head = (json.loads(Path(path).read_text()) for path in args.compare)
        lines, worse = compare(base, head)
        print("\n".join(lines) if lines else "no program's attempts or final state changed")
        return 1 if worse else 0
    if len(args.program) > 1:
        parser.error("name one program, or use --record")
    found, attempts = restarts(Path(args.program[0]) if args.program else ROOT / "pystachy.py")
    for index, (lines, round_) in enumerate(found):
        print(f"restart {index + 1}{' (a round from mark A)' if round_ else ''}: {lines[0]}")
        for line in lines[1:]:
            print(line)
    print(f"{attempts} inference attempt{'s' if attempts != 1 else ''}")
    return 0 if attempts == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
