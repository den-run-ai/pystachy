"""Compare two CPython method triage reports on the same qualified method identities, or gate one
report on a committed baseline of the methods that pass and the methods that differ.

usage: python3 tools/compare_cpython_methods.py BEFORE.json AFTER.json [--qualification Q.json]
       python3 tools/compare_cpython_methods.py --baseline BASELINE.txt CANDIDATE.json [--qualification Q.json]
       python3 tools/compare_cpython_methods.py --write-baseline BASELINE.txt REPORT.json [--qualification Q.json]

With --baseline, exit status 3 means a baseline method stopped matching or a method newly differs.
"""
import argparse
from collections import Counter
import json
from pathlib import Path


MATCHES = {"match", "match-python-int"}
OUTCOMES = MATCHES | {"differs", "compile-error", "timeout", "cpython-fail"}


def qualified_methods(report, *, oracle=False):
    if not isinstance(report, dict) or not isinstance(report.get("records"), list):
        raise ValueError("expected a report with a records list")
    if report.get("errors"):
        raise ValueError("report has extraction errors")
    seen = set()
    methods = {}
    for record in report["records"]:
        path = record["file"]
        name = record["test"]
        if not isinstance(path, str) or not path or not isinstance(name, str) or not name:
            raise ValueError("method records require a source path and test name")
        path = path.replace("\\", "/")
        # Existing triage reports can name the same pinned checkout by different absolute paths.
        _, marker, suffix = ("/" + path).rpartition("/Lib/test/")
        file = "Lib/test/" + suffix if marker else path
        key = file, name
        if key in seen:
            raise ValueError(f"duplicate method {file} {key[1]}")
        seen.add(key)
        status = record["cpython" if oracle else "status"]
        if status not in ({"ok", "fail"} if oracle else OUTCOMES):
            raise ValueError(f"unknown method status {status}")
        if status not in {"fail", "cpython-fail"}:
            methods[key] = status
    if not methods:
        raise ValueError("empty qualified method set")
    return methods


def select_cohort(report, selected, name):
    missing = selected.keys() - report.keys()
    if missing:
        raise ValueError(f"{name} lacks {len(missing)} qualified methods, including {min(missing)}")
    return {key: report[key] for key in selected}


def compare(before, after, qualification=None):
    prior = qualified_methods(before)
    current = qualified_methods(after)
    if qualification is not None:
        selected = qualified_methods(qualification, oracle=True)
        prior = select_cohort(prior, selected, "baseline")
        current = select_cohort(current, selected, "candidate")
    elif prior.keys() != current.keys():
        raise ValueError(f"qualification differs at {min(prior.keys() ^ current.keys())}; use identical method sets")
    gains, losses, newly_differing, no_longer_differing = [], [], [], []
    for key in sorted(prior):
        old, new = prior[key], current[key]
        change = {"file": key[0], "test": key[1], "before": old, "after": new}
        if (old in MATCHES) != (new in MATCHES):
            changed = gains if new in MATCHES else losses
            changed.append(change)
        if new == "differs" and old != "differs":
            newly_differing.append(change)
        if old == "differs" and new != "differs":
            no_longer_differing.append(change)
    return {"qualified": len(prior), "before": dict(Counter(prior.values())), "after": dict(Counter(current.values())),
            "newly_matching": gains, "no_longer_matching": losses,
            "newly_differing": newly_differing, "no_longer_differing": no_longer_differing}


BASELINE_KINDS = {"PASS": MATCHES, "DIFFERS": {"differs"}}


def write_baseline(report, header, qualification=None, unstable=()):
    """The baseline text of a report: one PASS or DIFFERS line per method, sorted by kind and identity.
    An UNSTABLE method, whose outcome varies between runs of one compiler, is named but never gated."""
    methods = qualified_methods(report)
    if qualification is not None:
        methods = select_cohort(methods, qualified_methods(qualification, oracle=True), "report")
    unstable = sorted(set(unstable))
    missing = [f"{file} {name}" for file, name in unstable if (file, name) not in methods]
    if missing:
        raise ValueError(f"unstable methods not in the report: {', '.join(missing)}")
    lines = [f"# {line}" if line else "#" for line in header]
    for kind, statuses in BASELINE_KINDS.items():
        lines += [f"{kind} {file} {name}" for (file, name), status in sorted(methods.items())
                  if status in statuses and (file, name) not in unstable]
    lines += [f"UNSTABLE {file} {name}" for file, name in unstable]
    return "\n".join(lines) + "\n"


def read_baseline(text):
    baseline, seen = {}, set()
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        row = line.split()
        if len(row) != 3 or row[0] not in (*BASELINE_KINDS, "UNSTABLE"):
            raise ValueError(f"baseline line {number}: expected PASS, DIFFERS or UNSTABLE, a file and a test")
        key = row[1], row[2]
        if key in seen:
            raise ValueError(f"baseline line {number}: duplicate method {row[1]} {row[2]}")
        seen.add(key)
        baseline[key] = row[0]
    if "PASS" not in baseline.values():
        raise ValueError("baseline names no passing method")
    return baseline


def gate(baseline, report, qualification=None):
    """Methods that left the baseline: a PASS method that no longer matches, or a method that
    differs without a DIFFERS line. Gains are listed so that the baseline can be raised.
    UNSTABLE methods are listed with their outcome and never fail the gate."""
    current = qualified_methods(report)
    if qualification is not None:
        current = select_cohort(current, qualified_methods(qualification, oracle=True), "candidate")
    select_cohort(current, baseline, "candidate")
    no_longer_matching, newly_differing, newly_matching, no_longer_differing, unstable = [], [], [], [], []
    for key in sorted(current):
        kind, status = baseline.get(key), current[key]
        change = {"file": key[0], "test": key[1], "baseline": kind, "after": status}
        if kind == "UNSTABLE":
            unstable.append(change)
            continue
        if kind == "PASS" and status not in MATCHES:
            no_longer_matching.append(change)
        if kind != "PASS" and status in MATCHES:
            newly_matching.append(change)
        if status == "differs" and kind != "DIFFERS":
            newly_differing.append(change)
        if kind == "DIFFERS" and status != "differs":
            no_longer_differing.append(change)
    return {"qualified": len(current), "baseline": dict(Counter(baseline.values())), "after": dict(Counter(current.values())),
            "passed": not no_longer_matching and not newly_differing,
            "no_longer_matching": no_longer_matching, "newly_differing": newly_differing,
            "newly_matching": newly_matching, "no_longer_differing": no_longer_differing, "unstable": unstable}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("reports", type=Path, nargs="+", help="BEFORE AFTER, or one report with --baseline or --write-baseline")
    parser.add_argument("--qualification", type=Path, help="compare the successful method identities from a frozen CPython qualification report")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--baseline", type=Path, help="fail (exit 3) when the report loses a PASS method or newly differs")
    mode.add_argument("--write-baseline", type=Path, metavar="BASELINE", help="write the report's PASS and DIFFERS methods")
    parser.add_argument("--header", action="append", default=[], help="a comment line for --write-baseline (repeatable)")
    parser.add_argument("--unstable", nargs=2, action="append", default=[], metavar=("FILE", "TEST"),
                        help="with --write-baseline, name a method whose outcome varies between runs; the gate reports it only")
    args = parser.parse_args()
    if (args.header or args.unstable) and not args.write_baseline:
        parser.error("--header and --unstable need --write-baseline")
    if len(args.reports) != (1 if args.baseline or args.write_baseline else 2):
        parser.error("give BEFORE and AFTER, or one report with --baseline or --write-baseline")
    try:
        qualification = json.loads(args.qualification.read_text()) if args.qualification else None
        reports = [json.loads(path.read_text()) for path in args.reports]
        if args.write_baseline:
            args.write_baseline.write_text(write_baseline(reports[0], args.header, qualification, map(tuple, args.unstable)))
            return
        if args.baseline:
            result = gate(read_baseline(args.baseline.read_text()), reports[0], qualification)
        else:
            result = compare(reports[0], reports[1], qualification)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(result, indent=2))
    if args.baseline and not result["passed"]:
        parser.exit(3, f"{parser.prog}: {len(result['no_longer_matching'])} baseline methods no longer match and "
                       f"{len(result['newly_differing'])} methods newly differ\n")


if __name__ == "__main__":
    main()
