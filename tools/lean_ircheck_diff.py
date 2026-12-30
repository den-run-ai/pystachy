#!/usr/bin/env python3
"""List the functions that the compiler's typed-IR verifier and the Lean checks disagree on.

The compiler checks its own typed IR (src/pystachy_compiler/ircheck.py with its union, class and
dynamic proofs: PYSTACHY_IRCHECK); the Lean checks (tools/lean_boundary) check the same snapshots
independently. Three of them state obligations the verifier also states: each function's shape
and def-before-use (shape), the guards of dynamic payload reads (payload) and closed-union reads
(union). A function one side accepts and the other rejects is a disagreement: a gap in one check,
or a defect the other misses. The other Lean checks (removed null checks, field initialization,
collector scanning, unchecked accesses, promoting ints) have no counterpart in the verifier; their
rejections are listed apart, as Lean's own.

Modes:

- programs (default): each named program, or the corpus (--corpus) that tools/lean_report.py
  checks, compiled once as lean_report compiles it (inspect_compiler --typed-after-only
  --guard-evidence --stop-after finalize, PYSTACHY_IRCHECK=1, which verifies each function after
  each pass that changed it); the verifier then checks each function of the final snapshot again,
  with its casts, and the Lean checks check the same snapshot.
- fixtures: each typed-IR text under tools/fixtures/typed_ir, by the verifier and Lean's shape
  check (the texts hold no tables that the payload and union adapters read).
- controls: every Lean control in tools/test_lean_*.py, run as they are, with each snapshot a Lean
  check rejects or refuses given to the verifier too. A control corrupts real IR as a compiler bug
  could, so a rejected function the verifier accepts is IR the verifier lets through: a gap in the
  verifier where the obligation is one it states. (The controls' snapshots have no casts:
  read_snapshot takes them out as lowering does, and a cast's reader then reads the value at
  another type, which the verifier may reject; such a rejection can only hide a disagreement.)

Exit 0 when the run completes, whatever it finds; 2 on an error. The report (--report) is JSON:
each disagreement with both verdicts, and the counts.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

import check_lean_access as access
import check_lean_boundary as boundary
import check_lean_corpus as corpus
import check_lean_fields as fields
import check_lean_guards as guards
import check_lean_shape as shape
import typed_ir_text

ROOT = corpus.ROOT
FIXTURES = ROOT / "tools/fixtures/typed_ir"
# (the Lean checks whose obligations the verifier also states, and the others)
OVERLAP = ("shape", "payload", "union")
LEAN_ONLY = ("null", "fields")
NOT_ACCEPTED = ("rejected", "unsupported", "error")
RANK = {"accepted": 0, "unsupported": 1, "rejected": 2, "error": 3}


def verifier_verdicts(snapshot, symbols=None):
    """{symbol: None (accepted) or the verifier's first finding} for each function of a typed-after
    snapshot (with its casts), or of those in symbols; the module's tables come from the snapshot
    (typed_ir_text.module_from_snapshot), as test_typed_ir_compile.py compiles them."""
    module = typed_ir_text.module_from_snapshot(snapshot)
    g = typed_ir_text.gen_for_module(module)
    verdicts = {}
    with typed_ir_text.module_settings(module):
        for fn in g.fns:
            if symbols is not None and fn.f.ll not in symbols:
                continue
            errors = io.StringIO()
            try:
                with contextlib.redirect_stderr(errors):
                    g.verify(fn, g.eh)
                verdicts[fn.f.ll] = None
            except SystemExit:
                found = typed_ir_text.REPORTED.search(errors.getvalue())
                verdicts[fn.f.ll] = found.group(3) if found else " ".join(errors.getvalue().split())[:300] or "failed"
    return verdicts


def category(finding):
    """Which obligation a verifier finding is about, by its text: union, payload or other."""
    if finding is None:
        return None
    if "union" in finding:
        return "union"
    if "dyn.payload" in finding or "payload" in finding:
        return "payload"
    return "other"


def lean_verdicts(snapshot, checker, access_checker):
    """{check: {symbol: (status, reason)}} for the functions each Lean check has obligations in:
    shape (every function), payload, union, and null and fields, which the guard check runs."""
    found = {check: {} for check in OVERLAP + LEAN_ONLY}
    records = [typed_ir_text.from_snapshot(function, snapshot.get("files", [])) for function in snapshot["functions"]]
    verdict, _ = shape.check(records)
    rejected = {r["symbol"]: r["reason"] for r in verdict["rejected"]}
    found["shape"] = {r["symbol"]: ("rejected", rejected[r["symbol"]]) if r["symbol"] in rejected else ("accepted", "")
                      for r in records}
    report, _ = boundary.check_all(copy.deepcopy(snapshot), checker)
    found["payload"] = {r["function"]: (r["status"], str(r.get("message") or r.get("error") or ""))
                        for r in report["functions"]}
    results, contracts = fields.check_all(copy.deepcopy(snapshot), checker)
    found["fields"] = {r["function"]: (r["status"], str(r.get("why") or "")) for r in results}
    report, _ = guards.check_all(copy.deepcopy(snapshot), checker, access_checker, field_results=(results, contracts))
    for record in report["records"]:
        check = "null" if record.get("scope") == guards.REMOVALS else "union"
        previous = found[check].get(record.get("function"))
        # (a function with several records: the worst decides)
        if previous is None or RANK.get(record.get("status"), 3) > RANK.get(previous[0], 3):
            found[check][record.get("function")] = (record.get("status"),
                                                    str(record.get("message") or record.get("error") or ""))
    return found


def disagreements(verifier, lean):
    """Each function the two sides disagree on: (kind, symbol, verifier finding, {check: verdict}).
    lean-rejects: the verifier accepts it and an overlapping Lean check does not; verifier-rejects:
    the verifier rejects it and every overlapping check with obligations in it accepts it;
    lean-only: a Lean check with no counterpart in the verifier does not accept it."""
    found = []
    for symbol in sorted(set(verifier) | {s for check in lean.values() for s in check}):
        finding = verifier.get(symbol)
        overlap = {check: lean[check][symbol] for check in OVERLAP if symbol in lean[check]}
        own = {check: lean[check][symbol] for check in LEAN_ONLY if symbol in lean[check]}
        failing = {check: v for check, v in overlap.items() if v[0] in NOT_ACCEPTED}
        if symbol in verifier and finding is None and failing:
            found.append(("lean-rejects", symbol, None, failing))
        elif finding is not None and not failing:
            found.append(("verifier-rejects", symbol, finding, overlap))
        for check, v in own.items():
            if v[0] in NOT_ACCEPTED:
                found.append(("lean-only", symbol, finding, {check: v}))
    return found


def inspected(program, timeout):
    """The typed-after snapshot of a corpus program, with its casts and without (read_snapshot), as
    tools/lean_report.py compiles it; or the error its compilation reported."""
    import lean_report
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
    env.update(PYSTACHY_HOME=str(ROOT), PYSTACHY_IRCHECK="1")
    path = corpus.located(program)
    if path.with_suffix(".path").is_file():
        env["PYSTACHY_PATH"] = path.with_suffix(".path").read_text().strip()
    with tempfile.TemporaryDirectory(prefix="pystachy-ircheck-diff-") as directory:
        output = Path(directory)
        code = lean_report.compiled(path, output, env, timeout)
        report = json.loads((output / "report.json").read_text()) if (output / "report.json").is_file() else {}
        if code or report.get("status") != "ok":
            messages = "; ".join(d.get("message", "") for d in report.get("diagnostics", []))
            return None, None, f"compilation {report.get('status', code)}: {messages}"[:500]
        raw = json.loads((output / "typed-after.json").read_text())
        return raw, boundary.read_snapshot(output / "typed-after.json", boundary.MAX_PROGRAM_BYTES)[0], None


def check_program(program, timeout=300, checker=boundary.DEFAULT_CHECKER, access_checker=None):
    """One program's record: its disagreements, or why it has none to give."""
    access_checker = access_checker or access.DEFAULT_CHECKER
    raw, snapshot, error = inspected(program, timeout)
    if error is not None:
        # (with PYSTACHY_IRCHECK=1 a verifier finding stops the compilation: no snapshot for Lean)
        return {"program": program, "error": error, "verifier_rejected": "bad IR" in error}
    try:
        verifier = verifier_verdicts(raw)
        lean = lean_verdicts(snapshot, checker, access_checker)
    except (boundary.Unsupported, OSError, ValueError, KeyError, RecursionError, typed_ir_text.TextError) as failure:
        return {"program": program, "error": f"{type(failure).__name__}: {failure}"[:500]}
    return {"program": program, "functions": len(verifier),
            "disagreements": [{"kind": kind, "function": symbol, "verifier": finding,
                               "verifier_category": category(finding),
                               "lean": {check: {"status": v[0], "reason": v[1][:300]} for check, v in verdicts.items()}}
                              for kind, symbol, finding, verdicts in disagreements(verifier, lean)]}


def check_fixtures(paths=None):
    """Each typed-IR text's functions, by the verifier and Lean's shape check."""
    records = []
    for path in paths or sorted(FIXTURES.glob("*.tir")):
        text = path.read_text()
        parsed = typed_ir_text.parse(text)
        module = parsed if isinstance(parsed, dict) else None
        functions = module["functions"] if module is not None else parsed
        with typed_ir_text.module_settings(module):
            # (each problem: "SYMBOL: unexpected error in block LABEL: FINDING", none expected)
            problems = typed_ir_text.verify_records(module, functions, [[] for _ in functions], False)
        reported = dict(p.split(": ", 1) for p in problems)
        verifier = {f["symbol"]: reported.get(f["symbol"]) for f in functions}
        verdict, _ = shape.check(functions)
        rejected = {r["symbol"]: r["reason"] for r in verdict["rejected"]}
        lean = {check: {} for check in OVERLAP + LEAN_ONLY}
        lean["shape"] = {f["symbol"]: ("rejected", rejected[f["symbol"]]) if f["symbol"] in rejected else ("accepted", "")
                         for f in functions}
        records.append({"program": str(path.relative_to(ROOT)), "functions": len(functions),
                        "disagreements": [{"kind": kind, "function": symbol, "verifier": finding,
                                           "verifier_category": category(finding),
                                           "lean": {c: {"status": v[0], "reason": v[1][:300]} for c, v in verdicts.items()}}
                                          for kind, symbol, finding, verdicts in disagreements(verifier, lean)]})
    return records


def check_controls(pattern="test_lean_*.py"):
    """Run the Lean controls, giving each snapshot a Lean check does not accept to the verifier too.
    The verifier states its obligations function by function (a read's proof, a writer's types),
    so it detects a corruption where it rejects some function of the corrupted program that it
    accepts in the unmodified one: a snapshot of the same functions that the same check accepted
    in the same test class (its reference). A corruption Lean rejects and the verifier detects in no
    function is listed, by control; with no reference, any verifier rejection counts as detection."""
    import check_lean_gc as collector
    recorded, current = [], ["?"]
    hooks = {"payload": (boundary, "check_all"), "union": (guards, "check_all"),
             "gc": (collector, "check_all"), "fields": (fields, "check_all")}
    originals = {name: getattr(module, attribute) for name, (module, attribute) in hooks.items()}

    def statuses(name, result):
        if name == "payload":
            return {r["function"]: r["status"] for r in result[0]["functions"]}
        if name == "fields":
            return {r["function"]: r["status"] for r in result[0]}
        return {r["function"]: r["status"] for r in result[0]["records"]}

    def wrapper(name):
        def run(snapshot, *args, **kwargs):
            before = copy.deepcopy(snapshot) if isinstance(snapshot, dict) else None
            result = originals[name](snapshot, *args, **kwargs)
            try:
                failing = sorted(s for s, status in statuses(name, result).items() if status in NOT_ACCEPTED)
            except (KeyError, TypeError, IndexError):
                return result
            if before is not None and isinstance(before.get("functions"), list):
                recorded.append((current[0], name, failing, before))
            return result
        return run

    class Recording(unittest.TextTestResult):
        def startTest(self, test):
            current[0] = test.id()
            super().startTest(test)

    for name, (module, attribute) in hooks.items():
        setattr(module, attribute, wrapper(name))
    try:
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tools"), pattern=pattern)
        unittest.TextTestRunner(stream=io.StringIO(), resultclass=Recording).run(suite)
    finally:
        for name, (module, attribute) in hooks.items():
            setattr(module, attribute, originals[name])

    def verdicts(snapshot):
        try:
            return verifier_verdicts(snapshot)
        except (KeyError, ValueError, TypeError, IndexError, AttributeError, typed_ir_text.TextError, SystemExit):
            return None  # (a hand-made snapshot without the tables the verifier needs)

    def group(test, name, snapshot):
        return (test.rsplit(".", 1)[0], name, tuple(sorted(str(f.get("symbol")) for f in snapshot["functions"])))
    references = {}
    for test, name, failing, snapshot in recorded:
        if not failing and group(test, name, snapshot) not in references:
            references[group(test, name, snapshot)] = verdicts(snapshot)
    found, detected, skipped, controls = [], 0, 0, 0
    for test, name, failing, snapshot in recorded:
        if not failing:
            continue
        controls += 1
        mutated = verdicts(snapshot)
        if mutated is None:
            skipped += 1
            continue
        reference = references.get(group(test, name, snapshot)) or {}
        if any(finding is not None and reference.get(symbol) is None for symbol, finding in mutated.items()):
            detected += 1
            continue
        found.append({"control": test, "check": name, "functions": failing, "overlaps": name in OVERLAP,
                      "reference": bool(reference)})
    return {"controls": controls, "skipped": skipped, "detected_by_verifier": detected, "missed_by_verifier": found}


def summarize(records):
    counts = {}
    for record in records:
        for d in record.get("disagreements", []):
            key = d["kind"] + ("" if d["kind"] != "lean-rejects" else ":" + "+".join(sorted(d["lean"])))
            counts[key] = counts.get(key, 0) + 1
    return {"programs": len(records), "errors": sum("error" in r for r in records),
            "functions": sum(r.get("functions", 0) for r in records), "disagreements": counts}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", nargs="?", choices=("programs", "fixtures", "controls"), default="programs")
    parser.add_argument("programs", nargs="*", help="programs mode: the programs (corpus-relative or paths)")
    parser.add_argument("--corpus", action="store_true", help="programs mode: every program lean_report checks")
    parser.add_argument("--shard", default="0/1", help="programs mode: I/N, every Nth program from the Ith")
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--report", type=Path, help="write the JSON report here")
    args = parser.parse_args(argv)
    try:
        if args.mode == "controls":
            result = check_controls()
            result["counts"] = {"controls": result["controls"], "skipped": result["skipped"],
                                "detected_by_verifier": result["detected_by_verifier"],
                                "missed_by_verifier": len(result["missed_by_verifier"]),
                                "missed_overlapping": sum(f["overlaps"] for f in result["missed_by_verifier"])}
        else:
            if args.mode == "fixtures":
                records = check_fixtures([Path(p).resolve() for p in args.programs] or None)
            else:
                programs = corpus.corpus() if args.corpus else args.programs
                index, count = (int(part) for part in args.shard.split("/"))
                records = []
                for position, program in enumerate(programs):
                    if position % count == index:
                        records.append(check_program(program, args.timeout))
                        print(f"{len(records)} {program}", file=sys.stderr, flush=True)
            result = {"summary": summarize(records), "records": records}
    except (OSError, ValueError, typed_ir_text.TextError) as error:
        print(f"lean_ircheck_diff: {error}", file=sys.stderr)
        return 2
    text = json.dumps(result, indent=1, sort_keys=True)
    if args.report:
        args.report.write_text(text + "\n")
    print(json.dumps(result.get("summary") or result.get("counts"), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
