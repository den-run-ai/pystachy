"""Tests of the Lean ratchet (lean_ratchet.py): which unproved functions fail it, how its baseline
is written and read, which programs a shard or case file selects, and the committed baseline and
CI steps.

They need no Lean checker: records are made by hand, as lean_report.check_program makes them."""
import contextlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock

import yaml

import check_lean_corpus as corpus
import lean_ratchet as ratchet
import lean_report as report

ROOT = Path(__file__).resolve().parents[1]


def row(*unproved):
    return {"functions": 1, "obligations": 2, "proved": 2 - len(unproved), "unproved": list(unproved)}


def item(function, status="rejected"):
    return {"function": function, "status": status, "obligations": 2, "reason": "a transfer is not justified"}


def record(program, **checks):
    full = {key: row() for key in ratchet.CHECKS if key not in ("int", "int_inline", "storage")}
    return {"program": program, "checks": dict(full, **checks), "seconds": 1.0}


class EntryTests(unittest.TestCase):
    def test_specializations_are_one_function_and_errors_are_not_entries(self):
        found = ratchet.entries(record("a.py", gc=row(item("@f.b.2"), item("@f.b.3"), item("@f.a", "unsupported"),
                                                         item("@f.c", "error"))))
        self.assertEqual(found, {"gc": [["@f.a", "unsupported"], ["@f.b", "rejected"]]})

    def test_a_program_with_every_function_proved_has_no_entries(self):
        self.assertEqual(ratchet.entries(record("a.py")), {})


class CompareTests(unittest.TestCase):
    baseline = {"a.py": {"gc": [["@f.old", "rejected"]], "union": [["@f.u", "unsupported"]]}}

    def test_a_function_the_baseline_does_not_list_is_new(self):
        new, stale, failed = ratchet.compare(self.baseline, [
            record("a.py", gc=row(item("@f.old"), item("@f.new")), union=row(item("@f.u", "unsupported"))),
            record("b.py", null=row(item("@f.n")))])
        self.assertEqual([(n["program"], n["check"], n["function"], n["status"]) for n in new],
                         [("a.py", "gc", "@f.new", "rejected"), ("b.py", "null", "@f.n", "rejected")])
        self.assertEqual((stale, failed), ([], []))

    def test_another_status_or_check_is_new_too(self):
        new, stale, _ = ratchet.compare(self.baseline, [
            record("a.py", gc=row(item("@f.old", "unsupported")), fields=row(item("@f.u", "unsupported")))])
        self.assertEqual([(n["check"], n["function"], n["status"]) for n in new],
                         [("fields", "@f.u", "unsupported"), ("gc", "@f.old", "unsupported")])
        self.assertEqual([(s["check"], s["function"]) for s in stale], [("union", "@f.u"), ("gc", "@f.old")])

    def test_a_proved_function_is_stale_and_does_not_offset_a_new_one(self):
        new, stale, _ = ratchet.compare(self.baseline, [record("a.py", gc=row(item("@f.other")))])
        self.assertEqual([n["function"] for n in new], ["@f.other"])
        self.assertEqual([s["function"] for s in stale], ["@f.u", "@f.old"])

    def test_failed_programs_and_checks_fail_and_are_not_compared(self):
        records = [{"program": "a.py", "error": "inspection error: it did not compile", "seconds": 1.0},
                   dict(record("b.py"), failed={"gc_check": "timed out"}),
                   record("c.py", gc=row(item("@f.c", "error")))]
        new, stale, failed = ratchet.compare(self.baseline, records)
        self.assertEqual((new, stale), ([], []))
        self.assertEqual([f["program"] for f in failed], ["a.py", "b.py", "c.py"])


class BaselineTests(unittest.TestCase):
    programs = {"b.py": {"union": [["@f.u", "unsupported"]], "gc": [["@f.a", "rejected"], ["@f.b", "rejected"]]},
                "a.py": {"null": [["@m.x$y", "rejected"]]}, "c.py": {}}

    def test_one_line_for_each_listed_program_in_byte_order_reads_back(self):
        text = ratchet.dump(self.programs)
        self.assertEqual([line.split(":")[0].strip() for line in text.splitlines()[3:-2]], ['"a.py"', '"b.py"'])
        data = json.loads(text)
        self.assertEqual(ratchet.baseline_problem(data), "")
        self.assertEqual(data["programs"], {name: checks for name, checks in self.programs.items() if checks})

    def test_malformed_baselines_are_rejected(self):
        for programs, problem in (({"a.py": {}}, "expected the functions"),
                                  ({"a.py": {"speed": [["@f", "rejected"]]}}, "unknown check"),
                                  ({"a.py": {"gc": [["@f", "accepted"]]}}, "neither accepted"),
                                  ({"a.py": {"gc": [["@f", "error"]]}}, "neither accepted"),
                                  ({"a.py": {"gc": [["@f"]]}}, "pairs"),
                                  ({"a.py": {"gc": [["@g", "rejected"], ["@f", "rejected"]]}}, "sorted"),
                                  ({"a.py": {"gc": [["@f", "rejected"], ["@f", "rejected"]]}}, "each once")):
            with self.subTest(programs=programs):
                self.assertIn(problem, ratchet.baseline_problem({"version": 1, "programs": programs}))
        self.assertIn("version", ratchet.baseline_problem({"version": 2, "programs": {}}))

    def test_rewriting_some_programs_keeps_the_others_and_names_each_change(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "BASELINE.json")
            baseline = {"a.py": {"gc": [["@f.a", "rejected"]]}, "b.py": {"null": [["@f.b", "rejected"]]}}
            lines = ratchet.rewrite(baseline, {"a.py": {"gc": [["@f.z", "rejected"]]}}, path)
            self.assertEqual(lines, ["added a.py: gc: @f.z rejected", "removed a.py: gc: @f.a rejected"])
            self.assertEqual(ratchet.load(path), {"a.py": {"gc": [["@f.z", "rejected"]]},
                                                  "b.py": {"null": [["@f.b", "rejected"]]}})
            lines = ratchet.rewrite(ratchet.load(path), {"a.py": {}}, path, whole=True)
            self.assertEqual(lines, ["removed a.py: gc: @f.z rejected", "removed b.py: null: @f.b rejected"])
            self.assertEqual(ratchet.load(path), {})


class CommandTests(unittest.TestCase):
    def run_main(self, argv, records, baseline):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "BASELINE.json")
            path.write_text(ratchet.dump(baseline))
            out = io.StringIO()
            with mock.patch.object(ratchet, "check", return_value=records) as checked, contextlib.redirect_stdout(out):
                code = ratchet.main([*argv, "--baseline", str(path), "--report", str(Path(directory, "r.json"))]
                                    if "--update" not in argv else [*argv, "--baseline", str(path)])
            written = json.loads(Path(directory, "r.json").read_text()) if Path(directory, "r.json").exists() else None
            return code, out.getvalue(), ratchet.load(path), written, checked

    def test_a_new_function_fails_and_a_proved_one_is_only_reported(self):
        program = corpus.corpus()[0]
        code, out, _, written, checked = self.run_main(
            [program], [record(program, gc=row(item("@f.new")))], {program: {"null": [["@f.gone", "rejected"]]}})
        self.assertEqual(code, 1)
        self.assertIn(f"new: {program}: gc: @f.new rejected", out)
        self.assertIn(f"proved (take it out with --update): {program}: null: @f.gone rejected", out)
        self.assertEqual((written["programs"], len(written["new"]), len(written["stale"])), (1, 1, 1))
        self.assertEqual(written["program_seconds"], {program: 1.0})
        self.assertEqual(checked.call_args.args[0], [program])
        code, *_ = self.run_main([program], [record(program)], {program: {"null": [["@f.gone", "rejected"]]}})
        self.assertEqual(code, 0)

    def test_update_rewrites_only_the_checked_programs_of_the_corpus(self):
        first, second = corpus.corpus()[:2]
        code, out, baseline, *_ = self.run_main(
            ["--update", first], [record(first, gc=row(item("@f.new")))],
            {first: {"null": [["@f.gone", "rejected"]]}, second: {"gc": [["@f.kept", "rejected"]]}})
        self.assertEqual(code, 0)
        self.assertEqual(baseline, {first: {"gc": [["@f.new", "rejected"]]}, second: {"gc": [["@f.kept", "rejected"]]}})
        self.assertIn(f"added {first}: gc: @f.new rejected", out)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            ratchet.main(["--update", "tools/lean_boundary/examples/gc_arrays.py"])

    def test_a_failure_stops_an_update(self):
        program = corpus.corpus()[0]
        code, _, baseline, *_ = self.run_main(["--update", program], [{"program": program, "error": "timed out"}],
                                              {program: {"gc": [["@f.kept", "rejected"]]}})
        self.assertEqual((code, baseline), (1, {program: {"gc": [["@f.kept", "rejected"]]}}))

    def test_shards_partition_the_corpus_and_case_files_select_its_programs(self):
        programs = corpus.corpus()
        shards = []
        for index in range(3):
            *_, checked = self.run_main(["--shard", f"{index}/3"], [], {})
            shards.append(checked.call_args.args[0])
        self.assertEqual(sorted(sum(shards, []), key=str.encode), programs)
        self.assertEqual(shards[1][:2], programs[1:6:3])
        with tempfile.NamedTemporaryFile("w", suffix=".log") as cases:
            cases.write(f"tests/errors/x.py\n{programs[5]}\n{programs[2]}\n")
            cases.flush()
            *_, checked = self.run_main(["--cases", cases.name], [], {})
        self.assertEqual(checked.call_args.args[0], [programs[2], programs[5]])
        # (with both, the halves of the programs a case file names: a PR's sample in two rows,
        # each program in one, in the corpus's order)
        with tempfile.NamedTemporaryFile("w", suffix=".log") as cases:
            cases.write("".join(f"{program}\n" for program in [*programs[7:2:-1], "tests/errors/x.py"]))
            cases.flush()
            halves = []
            for index in range(2):
                *_, checked = self.run_main(["--cases", cases.name, "--shard", f"{index}/2"], [], {})
                halves.append(checked.call_args.args[0])
        self.assertEqual(halves, [[programs[3], programs[5], programs[7]], [programs[4], programs[6]]])
        for bad in (["--shard", "3/3"], ["--shard", "x"], ["--shard", "0/2", programs[0]],
                    ["--cases", "pr-cases.log", programs[0]], ["--cases", "pr-cases.log", "--from-records", "r.jsonl"]):
            with self.subTest(bad=bad), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                ratchet.main(bad)

    def test_from_records_needs_a_complete_run_of_this_compiler_and_these_checkers(self):
        programs = corpus.corpus()
        current = report.inputs()
        header = {"commit": report.git("rev-parse", "--short=12", "HEAD").strip(),
                  "inputs": {**{group: {"digest": current[group]["digest"], "clean": True}
                                for group in ("compiler", "checkers")}, "corpus": {"clean": True}}}
        with tempfile.TemporaryDirectory() as directory:
            records, path = Path(directory, "records.jsonl"), Path(directory, "BASELINE.json")

            def run(header, rows):
                records.write_text("\n".join(json.dumps(line) for line in [{"header": header}, *rows]) + "\n")
                with contextlib.redirect_stdout(io.StringIO()):
                    return ratchet.main(["--from-records", str(records), "--baseline", str(path)])

            rows = [record(program) for program in programs]
            rows[3] = record(programs[3], gc=row(item("@f.x.2")))
            self.assertEqual(run(header, rows), 0)
            self.assertEqual(ratchet.load(path), {programs[3]: {"gc": [["@f.x", "rejected"]]}})
            stale = dict(header, inputs={"compiler": {"digest": "0" * 16, "clean": True},
                                         "checkers": header["inputs"]["checkers"]})
            # (records of another commit's corpus, of one this clone lacks, or of a corpus with
            # uncommitted changes describe other programs, whatever their names)
            unknown = dict(header, commit="0" * 12)
            dirty = dict(header, inputs={**header["inputs"], "corpus": {"clean": False}})
            for changed, partial in ((stale, rows), (header, rows[1:]),
                                     (header, rows[:-1] + [{"program": programs[-1], "error": "timed out"}]),
                                     (unknown, rows), (dirty, rows)):
                with self.subTest(rows=len(partial)), self.assertRaises(SystemExit):
                    run(changed, partial)

    def test_from_records_needs_the_corpus_of_the_records_commit(self):
        self.assertEqual(ratchet.corpus_changes("HEAD"), "")
        self.assertIn("not in this clone", ratchet.corpus_changes("0" * 12))
        specs = ratchet.corpus_specs()
        self.assertIn(":(glob)tests/**/*.py", specs)
        self.assertIn(":(glob)tools/rt_cpython/**/*.path", specs)
        self.assertFalse([spec for spec in specs if spec.startswith(":(glob)tools/**")])  # (not this tool's own)
        # the parent of the last commit that changed a program has another corpus
        last = report.git("log", "-n1", "--format=%H", "--", "tests/programs").strip()
        if not last or subprocess.run(["git", "rev-parse", "--verify", "--quiet", last + "^"], cwd=ratchet.ROOT,
                                      capture_output=True).returncode != 0:
            self.skipTest("this clone lacks the history before the last change to a program")
        self.assertIn("changed since", ratchet.corpus_changes(last + "^"))


class CommittedTests(unittest.TestCase):
    def test_the_baseline_is_well_formed_and_names_programs_of_the_corpus(self):
        data = json.loads(ratchet.BASELINE.read_text())
        self.assertEqual(ratchet.baseline_problem(data), "")
        self.assertEqual(ratchet.BASELINE.read_text(), ratchet.dump(data["programs"]))
        self.assertEqual(sorted(set(data["programs"]) - set(corpus.corpus())), [])

    def test_full_runs_check_each_shard_once_and_prs_their_sample(self):
        jobs = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
        # (a PR's x86 native-aot-1 and hosted check the halves of the PR sample, which every PR
        # group writes, each half once)
        steps = {step.get("name"): step for step in jobs["verification"]["steps"]}
        step = steps["Lean ratchet"]
        self.assertEqual(step["if"], "matrix.machine == 'x86_64' && github.event_name == 'pull_request' && "
                                     "(matrix.group == 'native-aot-1' || matrix.group == 'hosted')")
        # (the PR matrix, the first list of fromJSON(github.event_name == 'pull_request' && '[...]' || '[...]'))
        self.assertLessEqual({"hosted", "native-aot-1"},
                             set(json.loads(jobs["verification"]["strategy"]["matrix"]["group"].split("'")[3])))
        self.assertEqual(step["env"]["VERIFY_GROUP"], "${{ matrix.group }}")
        cache = steps["Cache the pinned Lean release archive"]["if"]
        self.assertIn("matrix.group == 'native-aot-1'", cache)
        self.assertIn("(github.event_name == 'pull_request' && matrix.group == 'hosted')", cache)
        # (the step itself, with an inert make and Lean installer)
        with tempfile.TemporaryDirectory() as directory:
            bin_dir = Path(directory)
            for name, text in (("make", 'printf "%s\\n" "$@"\n'), ("python3", 'echo "$0"\n')):
                (bin_dir / name).write_text("#!/bin/sh\n" + text)
                (bin_dir / name).chmod(0o755)
            halves = {}
            for group in ("native-aot-1", "hosted", "native-aot-0"):
                done = subprocess.run(["bash", "--noprofile", "--norc", "-e", "-c", step["run"]], capture_output=True,
                                      text=True, timeout=10, cwd=directory,
                                      env={"PATH": f"{bin_dir}:/usr/bin:/bin", "VERIFY_GROUP": group})
                if group == "native-aot-0":
                    self.assertNotEqual(done.returncode, 0)
                    continue
                self.assertEqual(done.returncode, 0, done.stderr)
                target, flags = done.stdout.splitlines()
                self.assertEqual(target, "lean-ratchet")
                found = re.fullmatch(r"LEAN_RATCHET_FLAGS=--cases build/verify/pr-cases\.log --shard (\d+)/2 "
                                     r"--jobs 4 --report build/verify/lean-ratchet\.json", flags)
                self.assertIsNotNone(found, flags)
                halves[group] = int(found.group(1))
        self.assertEqual(sorted(halves.values()), [0, 1])
        # (full runs check the whole corpus in rows of their own, in the qualification job that PRs
        # skip as one check row: lean-ratchet-I checks shard I of N, each once)
        job = jobs["qualification"]
        self.assertEqual(job["if"], "github.event_name != 'pull_request'")
        tasks = job["strategy"]["matrix"]["task"]
        shards = [int(task.removeprefix("lean-ratchet-")) for task in tasks if task.startswith("lean-ratchet-")]
        steps = {step.get("name"): step for step in job["steps"]}
        run = steps["Lean ratchet"]["run"]
        count = re.search(r"--shard \$\{TASK#lean-ratchet-\}/(\d+) ", run)
        self.assertIsNotNone(count, run)
        self.assertEqual(shards, list(range(int(count.group(1)))))
        self.assertEqual(steps["Lean ratchet"]["env"]["TASK"], "${{ matrix.task }}")
        for name in ("Cache the pinned Lean release archive", "Lean ratchet", "Upload Lean ratchet report"):
            self.assertIn("startsWith(matrix.task, 'lean-ratchet-')", steps[name]["if"])

if __name__ == "__main__":
    unittest.main()
