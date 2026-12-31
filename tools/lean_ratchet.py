#!/usr/bin/env python3
"""Fail when a Lean check leaves a function unproved that the baseline does not list.

tools/lean_boundary/BASELINE.json lists, for each program of tools/lean_report.py's corpus
(every differential test program and deviation), the functions that each of its checks leaves
unproved there, rejected or unsupported, named without their specialization number. A check
that leaves another function unproved in a program, a program that does not compile or a check
that does not complete fails the ratchet: a proof cannot silently regress, and a function proved
elsewhere does not make up for it. A listed function that is now proved only is reported, so
that a change that proves functions in programs a PR's sample leaves out does not fail main;
--update or --from-records takes it out.

  python3 tools/lean_ratchet.py [--shard I/N] [--cases FILE] [--jobs N] [--report OUT.json] [PROGRAM.py ...]
      check the programs (default: the whole corpus; with --shard the corpus's programs at
      positions I modulo N, with --cases those FILE names one per line, and with both the
      programs FILE names at positions I modulo N of them) and compare; exit 1 on a function
      the baseline does not list, a failed program or check
  python3 tools/lean_ratchet.py --update PROGRAM.py ...
      check the programs and rewrite their entries: for a change that leaves a function
      unproved, whose review says why, or that proves one
  python3 tools/lean_ratchet.py --from-records RECORDS.jsonl
      rewrite the whole baseline from the record file of a complete `make lean-report` run
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import check_lean_access as access
import check_lean_boundary as boundary
import check_lean_corpus as corpus
import check_lean_storage_corpus as storage_corpus
import lean_report

ROOT = corpus.ROOT
BASELINE = ROOT / "tools/lean_boundary/BASELINE.json"
CHECKS = tuple(key for key, *_ in lean_report.CHECKS)
VERSION = 1


def entries(record):
    """A program's unproved functions by check, each [function, status] once, sorted. Errors are
    failures (lean_report.failures), not entries."""
    found = {}
    for check, result in record.get("checks", {}).items():
        listed = sorted({(lean_report.base(item["function"]), str(item["status"]))
                         for item in result.get("unproved", []) if item["status"] != "error"})
        if listed:
            found[check] = [list(item) for item in listed]
    return found


def baseline_problem(data):
    """Why data is not a valid baseline, or ""."""
    if (not isinstance(data, dict) or set(data) != {"version", "programs"} or data["version"] != VERSION
            or not isinstance(data["programs"], dict)):
        return f"expected version {VERSION} and its programs"
    for program, checks in data["programs"].items():
        if not isinstance(checks, dict) or not checks:
            return f"{program}: expected the functions its checks leave unproved"
        for check, listed in checks.items():
            if check not in CHECKS:
                return f"{program}: unknown check {check!r}"
            if (not isinstance(listed, list) or not listed
                    or any(not isinstance(item, list) or len(item) != 2 or not all(isinstance(x, str) for x in item)
                           or item[1] in ("accepted", "error") for item in listed)):
                return f"{program}: {check}: expected [function, status] pairs, neither accepted nor an error"
            if listed != sorted(listed) or len({tuple(item) for item in listed}) != len(listed):
                return f"{program}: {check}: expected sorted pairs, each once"
    return ""


def load(path=BASELINE):
    data = json.loads(Path(path).read_text())
    problem = baseline_problem(data)
    if problem:
        raise SystemExit(f"{path}: {problem}")
    return data["programs"]


def dump(programs):
    """The baseline's text: one line for each program, in byte order, so that a change's diff
    names the programs whose entries it changes."""
    names = sorted((name for name in programs if programs[name]), key=str.encode)
    lines = ["{", f' "version": {VERSION},', ' "programs": {']
    for index, name in enumerate(names):
        checks = {check: programs[name][check] for check in sorted(programs[name])}
        lines.append(f"  {json.dumps(name)}: {json.dumps(checks)}" + ("," if index < len(names) - 1 else ""))
    return "\n".join(lines + [" }", "}"]) + "\n"


def compare(baseline, records):
    """The functions left unproved that the baseline does not list (new), those it lists that
    are now proved (stale), and the failures of programs and checks: a failed program's
    entries are not compared."""
    new, stale, failed = [], [], []
    for record in sorted(records, key=lambda record: record["program"].encode()):
        problems = lean_report.failures(record)
        if problems:
            failed += problems
            continue
        listed, found = baseline.get(record["program"], {}), entries(record)
        for check in CHECKS:
            want = {tuple(item) for item in listed.get(check, [])}
            have = {tuple(item) for item in found.get(check, [])}
            new += [{"program": record["program"], "check": check, "function": function, "status": status}
                    for function, status in sorted(have - want)]
            stale += [{"program": record["program"], "check": check, "function": function, "status": status}
                      for function, status in sorted(want - have)]
    return new, stale, failed


def selected(args, parser):
    programs = corpus.corpus()
    if args.cases:
        named = set(Path(args.cases).read_text().split())
        programs = [program for program in programs if program in named]
    if args.shard:
        try:
            index, count = (int(part) for part in args.shard.split("/"))
        except ValueError:
            parser.error("--shard takes I/N")
        if not 0 <= index < count:
            parser.error("--shard needs 0 <= I < N")
        # (of the corpus, or with --cases of the programs FILE names: a PR's sample in halves)
        return [program for position, program in enumerate(programs) if position % count == index]
    if args.cases:
        return programs
    if args.programs:
        if len(set(args.programs)) != len(args.programs):
            parser.error("duplicate programs")
        return list(args.programs)
    return programs


def check(programs, args):
    """Each program's lean_report record, every check run as `make lean-report` runs it."""
    promoting = set(storage_corpus.select(programs))
    options = argparse.Namespace(jobs=args.jobs, start_method="forkserver", timeout=args.timeout,
                                 checker=boundary.DEFAULT_CHECKER, access_checker=access.DEFAULT_CHECKER)
    records = []
    with tempfile.TemporaryDirectory(prefix="pystachy-lean-ratchet-") as shared:
        database = lean_report.results_database(Path(shared) / "results.db")
        for record in lean_report.checked_records(options, programs, promoting, database):
            records.append(record)
            if args.progress:
                print(f"{len(records)}/{len(programs)} {record['program']} {record['seconds']}s",
                      file=sys.stderr, flush=True)
    return records


def describe(item):
    return f"{item['program']}: {item['check']}: {item['function'] or '(no function)'} {item['status']}"


def rewrite(baseline, found, path, whole=False):
    """Write the baseline with found's programs' entries in place of theirs (whole: found
    alone); lines naming the entries added and removed."""
    lines = []
    for program in sorted(set(found) | (set(baseline) if whole else set()), key=str.encode):
        before = {(check, *item) for check, listed in baseline.get(program, {}).items() for item in listed}
        after = {(check, *item) for check, listed in found.get(program, {}).items() for item in listed}
        lines += [f"added {program}: {check}: {function} {status}" for check, function, status in sorted(after - before)]
        lines += [f"removed {program}: {check}: {function} {status}"
                  for check, function, status in sorted(before - after)]
    Path(path).write_text(dump(found if whole else {**baseline, **found}))
    return lines


def corpus_specs():
    """Pathspecs of the Python sources and import path files that the corpus's programs may
    read besides the compiler's (lean_report's compiler group): those in the directories of the
    programs and of their NAME.path entries (tests/, tools/rt_cpython, a port's directory, ...)
    and below them, and at the top of the checkout where an entry names it."""
    directories = set()
    for program in corpus.corpus():
        directories.add(Path(program).parent.as_posix())
        sidecar = (ROOT / program).with_suffix(".path")
        for entry in sidecar.read_text().strip().split(":") if sidecar.is_file() else []:
            if entry:
                directories.add(Path(os.path.normpath(entry)).as_posix())
    specs = []
    for directory in sorted(directories):
        prefix = "" if directory == "." else directory + "/**/"
        specs += [f":(glob){prefix}*.py", f":(glob){prefix}*.path"]
    return specs


def corpus_changes(commit):
    """Why the corpus's sources (corpus_specs) here are not those of commit, the one a record
    file was made from: "" when they are the same, committed and unmodified."""
    if not isinstance(commit, str) or not commit or subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}"], cwd=ROOT,
            capture_output=True).returncode != 0:
        return f"its commit {commit!r} is not in this clone (fetch it)"
    specs = corpus_specs()
    if subprocess.run(["git", "diff", "--cached", "--quiet", commit, "--", *specs], cwd=ROOT).returncode != 0:
        return f"the corpus's programs or the files they import changed since its commit {commit}"
    listed = lean_report.git("ls-files", "--stage", "-z", "--", *specs)
    if lean_report.git("ls-files", "--others", "-z", "--", *specs) or not lean_report.working_matches_index(listed):
        return "the corpus's programs or the files they import have uncommitted changes"
    return ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("programs", nargs="*", help="check these instead of the corpus")
    parser.add_argument("--shard", metavar="I/N",
                        help="the corpus's programs at positions I modulo N (with --cases, of those FILE names)")
    parser.add_argument("--cases", metavar="FILE", help="the corpus's programs that FILE names, one per line")
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--update", action="store_true", help="rewrite the checked programs' entries")
    parser.add_argument("--from-records", type=Path, metavar="RECORDS",
                        help="rewrite the baseline from a complete lean-report record file")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--timeout", type=float, default=600, help="seconds per inspection")
    parser.add_argument("--report", type=Path, help="write the totals and every difference to this JSON file")
    parser.add_argument("--progress", action="store_true", help="print each checked program to stderr")
    args = parser.parse_args(argv)
    if sum(map(bool, (args.shard or args.cases, args.programs, args.from_records))) > 1:
        parser.error("choose --shard or --cases (or both), --from-records or programs")
    if args.update and (not args.programs or set(args.programs) - set(corpus.corpus())):
        parser.error("--update needs programs of the corpus, whose entries it rewrites")
    if args.jobs < 1 or args.timeout <= 0:
        parser.error("use at least one worker and a positive timeout")
    # (--from-records may make the first baseline)
    baseline = load(args.baseline) if args.baseline.is_file() or not args.from_records else {}
    if args.from_records:
        header, records = lean_report.load(args.from_records)
        # (made from this checkout's compiler and checkers, without changes, and from its
        # corpus's programs and the files they import, at the commit the records name: the
        # corpus group's digest also covers every other Python file, this tool's own among them)
        current = lean_report.inputs()
        if any(header.get("inputs", {}).get(group) != {"digest": current[group]["digest"], "clean": True}
               or not current[group]["clean"] for group in ("compiler", "checkers")):
            raise SystemExit(f"{args.from_records} was not made from this checkout's compiler and checkers, "
                             "without changes: run make lean-report again")
        changed = corpus_changes(header.get("commit")) or (
            "" if header.get("inputs", {}).get("corpus", {}).get("clean") is True
            else "its corpus had uncommitted changes")
        if changed:
            raise SystemExit(f"{args.from_records} does not describe this checkout's corpus: {changed}")
        problems = [item for record in records for item in lean_report.failures(record)]
        missing = set(corpus.corpus()) - {record["program"] for record in records}
        if problems or missing or len(records) != len({record["program"] for record in records}):
            raise SystemExit(f"{args.from_records} is not a complete run: {len(problems)} failures, "
                             f"{len(missing)} programs of the corpus missing")
        extra = sorted({record["program"] for record in records} - set(corpus.corpus()), key=str.encode)
        if extra:
            raise SystemExit(f"{args.from_records} checks programs outside the corpus: {', '.join(extra[:5])}")
        found = {record["program"]: entries(record) for record in records}
        lines = rewrite(baseline, found, args.baseline, whole=True)
        print("\n".join(lines + [f"{sum(map(bool, found.values()))} of {len(found)} programs listed, "
                                 f"{sum(len(listed) for checks in found.values() for listed in checks.values())} entries"]))
        return 0
    programs = selected(args, parser)
    started = time.monotonic()
    records = check(programs, args)
    new, stale, failed = compare(baseline, records)
    if args.update:
        if failed:
            print("\n".join(f"failed: {item['program']}: {item['reason']}" for item in failed))
            return 1
        print("\n".join(rewrite(baseline, {record["program"]: entries(record) for record in records}, args.baseline)))
        return 0
    lines = [f"{len(records)} programs checked, {len(new)} functions newly unproved, {len(failed)} failures, "
             f"{len(stale)} listed functions now proved"]
    lines += [f"new: {describe(item)}" for item in new]
    lines += [f"failed: {item['program']}: {item['reason']}" for item in failed]
    lines += [f"proved (take it out with --update): {describe(item)}" for item in stale]
    print("\n".join(lines))
    if args.report:
        args.report.write_text(json.dumps({
            "programs": len(records), "new": new, "stale": stale, "failed": failed,
            "seconds": round(time.monotonic() - started, 1),
            "worker_seconds": round(sum(record.get("seconds", 0) for record in records), 1),
            # (each program's, to balance the rows that share a PR's sample)
            "program_seconds": {record["program"]: record.get("seconds", 0) for record in records}},
            indent=1) + "\n")
    return 1 if new or failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
