"""Checks of the pyperformance controller and of the ports' records; LLVM is not required."""
import ast
import contextlib
import io
import json
import os
import re
import runpy
import shlex
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest import mock

import bench_pyperformance as bench
from pytest_native_codegen import generate


class CensusTests(unittest.TestCase):
    UPSTREAM = ("import math\n\nimport pyperf\n\n\ndef bench_x(loops):\n    t0 = pyperf.perf_counter()\n"
                "    return pyperf.perf_counter() - t0\n\n\nif __name__ == \"__main__\":\n"
                "    runner = pyperf.Runner()\n    runner.bench_time_func('x', bench_x)\n")

    def test_census_ignores_callers_module_path(self):
        source = self.UPSTREAM.encode()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            archive = directory / "upstream.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                entry = tarfile.TarInfo(bench.SDIST_DIR + "bm_new/run_benchmark.py")
                entry.size = len(source)
                tar.addfile(entry, io.BytesIO(source))
            compiler = directory / "compiler.py"
            # A real subprocess makes its result depend on the inherited search path.
            compiler.write_text("import os, sys\n"
                                "if 'PYSTACHY_PATH' in os.environ:\n"
                                "    print('error: external module path', file=sys.stderr)\n"
                                "    sys.exit(1)\n")
            report_path = directory / "report.json"
            with mock.patch.dict(os.environ, PYSTACHY_PATH=str(directory / "external")), \
                    mock.patch.object(bench, "metadata", return_value={}), \
                    mock.patch.object(bench, "SDIST_SHA256", bench.digest(archive.read_bytes())), \
                    mock.patch.dict(bench.UPSTREAM, {"new": bench.digest(source)}, clear=True), \
                    mock.patch.dict(bench.CENSUS_CALLS, {"new": "bench_x(1)"}, clear=True), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                status = bench.main(["--census", str(archive), "--json", str(report_path),
                                     "--compiler", shlex.join([sys.executable, str(compiler)])])
                self.assertEqual(os.environ["PYSTACHY_PATH"], str(directory / "external"))
            self.assertEqual(status, 0)
            report = json.loads(report_path.read_text())
            self.assertEqual(report["benchmarks"][0]["compile_status"], "compiled")

    def test_extracted_census_pins_each_source_without_claiming_an_sdist_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bm_new" / "run_benchmark.py"
            source.parent.mkdir()
            source.write_text(self.UPSTREAM)
            hashed = bench.digest(source.read_bytes())
            args = SimpleNamespace(census=tmp, timeout=1)
            with mock.patch.dict(bench.UPSTREAM, {"new": hashed}, clear=True), \
                    mock.patch.dict(bench.CENSUS_CALLS, {"new": "bench_x(1)"}, clear=True), \
                    mock.patch.object(bench.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")), \
                    contextlib.redirect_stdout(io.StringIO()):
                report, valid = bench.census(args, ["compiler"], {})
                self.assertTrue(valid)
                self.assertIsNone(report["sdist_sha256"])
                self.assertEqual(report["benchmarks"][0]["source_sha256"], hashed)
                source.write_text(self.UPSTREAM + "# modified")
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    bench.census(args, ["compiler"], {})

    def test_runner_is_replaced_by_the_call_and_lines_are_kept(self):
        source = bench.census_source(self.UPSTREAM, "a = 1\nbench_x(a)")
        lines = source.split("\n")
        self.assertNotIn("pyperf", source.replace("time.perf_counter", ""))
        self.assertEqual(lines[5], "def bench_x(loops):")  # (line 6, as upstream)
        self.assertEqual(lines[6], "    t0 = time.perf_counter()")
        self.assertTrue(source.endswith("if __name__ == \"__main__\":\n    a = 1\n    bench_x(a)\n"))
        compile(source, "bm_x.py", "exec")

    def test_standins_precede_the_main_and_lines_are_kept(self):
        source = bench.census_source(self.UPSTREAM, "bench_x(Args().n)",
                                     "class Args:\n    def __init__(self) -> None:\n        self.n = 1\n")
        lines = source.split("\n")
        self.assertEqual(lines[5], "def bench_x(loops):")
        self.assertLess(source.index("class Args:"), source.index("if __name__"))
        self.assertTrue(source.endswith("if __name__ == \"__main__\":\n    bench_x(Args().n)\n"))
        compile(source, "bm_x.py", "exec")

    def test_chaos_standins_serve_its_main(self):
        # The shape of bm_chaos's main: it records parsed arguments as runner metadata and has the
        # runner time a method with them.
        upstream = ("import pyperf\n\nDEFAULT_THICKNESS = 0.25\nDEFAULT_WIDTH = 256\nDEFAULT_HEIGHT = 256\n"
                    "DEFAULT_ITERATIONS = 5000\nDEFAULT_RNG_SEED = 1234\nSEEN = []\n\n\n"
                    "def create(w, h, iterations, filename, rng_seed):\n"
                    "    SEEN.append((w, h, iterations, filename, rng_seed))\n\n\n"
                    "def main(runner, args):\n"
                    "    runner.metadata['chaos_thickness'] = args.thickness\n"
                    "    runner.metadata['chaos_width'] = args.width\n"
                    "    runner.bench_func('chaos', create, args.width, args.height, args.iterations,\n"
                    "                      args.filename, args.rng_seed)\n\n\n"
                    "if __name__ == \"__main__\":\n    runner = pyperf.Runner()\n")
        source = bench.census_source(upstream, bench.CENSUS_CALLS["chaos"], bench.CENSUS_STANDINS["chaos"])
        namespace = {"__name__": "__main__"}
        exec(compile(source, "bm_chaos.py", "exec"), namespace)
        self.assertEqual(namespace["SEEN"], [(256, 256, 5000, None, 1234)])
        self.assertLessEqual(set(bench.CENSUS_STANDINS), set(bench.CENSUS_CALLS))

    def test_first_error_drops_the_chain_of_calls(self):
        output = ("bm_x.py:7: error: expected int, got float (compiling f(int) for the call at bm_x.py:9; "
                  "compiling g() for the call at bm_x.py:12)\nmore\n")
        self.assertEqual(bench.first_error(output), "bm_x.py:7: error: expected int, got float")
        self.assertEqual(bench.first_error(""), "")

    def test_every_changed_hunk_needs_a_note(self):
        upstream = "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\nf = 6\ng = 7\nh = 8\n"
        marked = upstream.replace("b = 2", "b = 2.0  # Pystachy port: a float")
        self.assertEqual(bench.unmarked_hunks(upstream, marked), [])
        unmarked = marked.replace("g = 7", "g = 7.0")
        self.assertEqual(bench.unmarked_hunks(upstream, unmarked), ["7-7"])
        main = unmarked.replace("e = 5", "# Pystachy port: a deterministic main replaces pyperf.Runner")
        self.assertEqual(bench.unmarked_hunks(upstream, main), [])

    def test_successful_unported_census_is_not_reported_as_blocked(self):
        # A newly supported upstream workload is not automatically a delivered port.
        source = self.UPSTREAM.encode()
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary) / "upstream.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                entry = tarfile.TarInfo(bench.SDIST_DIR + "bm_new/run_benchmark.py")
                entry.size = len(source)
                tar.addfile(entry, io.BytesIO(source))
            args = SimpleNamespace(census=str(archive), timeout=5)
            for code in (0, 1):
                output = io.StringIO()
                result = subprocess.CompletedProcess([], code, "", "error: unsupported" if code else "")
                with mock.patch.object(bench, "SDIST_SHA256", bench.digest(archive.read_bytes())), \
                        mock.patch.dict(bench.UPSTREAM, {"new": bench.digest(source)}, clear=True), \
                        mock.patch.dict(bench.CENSUS_CALLS, {"new": "bench_x(1)"}, clear=True), \
                        mock.patch.object(bench.subprocess, "run", return_value=result), \
                        contextlib.redirect_stdout(output):
                    report, valid = bench.census(args, ["compiler"], {})
                self.assertTrue(valid)  # Provenance validity is separate from compilation.
                row = report["benchmarks"][0]
                self.assertFalse(row["ported"])
                self.assertEqual(row["compile_status"], "error" if code else "compiled")
                self.assertIn("| blocked |" if code else "| runner-only compiles; not ported |", output.getvalue())


class TimingTests(unittest.TestCase):
    """The seconds a port prints are for what pyperf would time (TIMED_PART)."""

    def port(self, name):
        return bench.port_path(name).read_text()

    def test_every_port_times_what_pyperf_times(self):
        self.assertEqual(set(bench.TIMED_PART), set(bench.BENCHMARKS))
        for name in sorted(bench.BENCHMARKS):
            with self.subTest(name=name):
                self.assertEqual(bench.timing_errors(name, self.port(name)), [])

    def test_work_inside_a_functions_timer_is_reported(self):
        # regex_v8's checksum belongs after the timed loops, as upstream times only the blocks
        text = self.port("regex_v8")
        stop = "    TIMED.append(time.perf_counter() - t0)  # Pystachy port: the seconds, which upstream returns\n"
        self.assertIn(stop, text)
        prefix, suffix = text.replace(stop, "").rsplit("    return total\n", 1)
        moved = prefix + stop + "    return total\n" + suffix
        self.assertEqual(bench.timing_errors("regex_v8", moved), ["bench_regex_v8(): the timer is not around one loop"])
        self.assertIn("the main does not print sum(TIMED), without a timer of its own",
                      bench.timing_errors("regex_v8", text.replace("sum(TIMED)", "time.perf_counter() - t0")))

    def test_setup_inside_the_mains_timer_is_reported(self):
        # chaos builds its game once, outside the timed loop, as upstream's runner does
        text = self.port("chaos")
        setup = "    chaos = main()\n    t0 = time.perf_counter()\n"
        self.assertIn(setup, text)
        timed = text.replace(setup, "    t0 = time.perf_counter()\n    chaos = main()\n")
        self.assertEqual(bench.timing_errors("chaos", timed), ["the main times more than one loop of one statement"])
        other = text.replace("im = chaos.create_image_chaos(", "im = chaos.create_image(")
        self.assertEqual(bench.timing_errors("chaos", other), ["the main's timed loop does not call create_image_chaos()"])

    def test_upstream_timed_part(self):
        time_func = CensusTests.UPSTREAM.replace("    return pyperf", "    for _ in range(loops):\n        pass\n"
                                                 "    return pyperf")
        self.assertEqual(bench.upstream_timed_part(time_func), (["bench_x"], []))
        self.assertEqual(bench.upstream_timed_part(CensusTests.UPSTREAM),
                         (["bench_x"], ["bench_x(): its timer is not around one loop"]))
        func = "import pyperf\n\n\ndef f(n):\n    return n\n\n\nrunner = pyperf.Runner()\nrunner.bench_func('f', game.f, 1)\n"
        self.assertEqual(bench.upstream_timed_part(func), ("f", []))

    def test_several_bench_func_targets_have_one_timed_loop_each(self):
        # pprint: upstream calls bench_func() for _safe_repr() and again for pformat()
        text = self.port("pprint")
        again = text.replace("safe = p._safe_repr(data, {}, None, 0)", "safe = p.pformat(data)")
        self.assertNotEqual(again, text)
        self.assertEqual(bench.timing_errors("pprint", again),
                         ["the main's timed loops do not call _safe_repr(), pformat(), one each"])
        loop = "        text = p.pformat(data)\n"
        self.assertIn(loop, text)
        self.assertEqual(bench.timing_errors("pprint", text.replace(loop, loop + "        data = data[:]\n")),
                         ["the main times more than one loop of one statement for a target"])
        stop = "    seconds += time.perf_counter() - t0\n    print("
        self.assertIn(stop, text)
        self.assertEqual(bench.timing_errors("pprint", text.replace(stop, "    print(")),
                         ["the main does not print the seconds that its timed loops add up"])
        func = ("import pyperf\n\n\nrunner = pyperf.Runner()\nrunner.bench_func('b', p.b, 1)\n"
                "runner.bench_func('a', p.a)\n")
        self.assertEqual(bench.upstream_timed_part(func), (("a", "b"), []))

    def test_a_timer_inside_the_loop_is_around_one_statement(self):
        # gc_collect times each loop's collection, not the cycles that the loop builds first
        text = self.port("gc_collect")
        start = "        t0 = time.perf_counter()  # Pystachy port: pyperf.perf_counter()\n"
        build = "        all_cycles = create_gc_cycles(cycles, links)\n"
        self.assertIn(start, text)
        self.assertIn(build, text)
        moved = text.replace(start, "").replace(build, start + build)
        self.assertEqual(bench.timing_errors("gc_collect", moved),
                         ["benchamark_collection(): the timer is not around one loop"])
        inside = ("import pyperf\n\n\ndef bench_x(loops):\n    total = 0\n    for _ in range(loops):\n"
                  "        t0 = pyperf.perf_counter()\n        work()\n        total += pyperf.perf_counter() - t0\n"
                  "    return total\n\n\nrunner = pyperf.Runner()\nrunner.bench_time_func('x', bench_x)\n")
        self.assertEqual(bench.upstream_timed_part(inside), (["bench_x"], []))
        self.assertEqual(bench.upstream_timed_part(inside.replace("        work()\n", "        work()\n        more()\n")),
                         (["bench_x"], ["bench_x(): its timer is not around one loop"]))

    def test_ports_named_for_library_modules_do_not_shadow_them(self):
        for name in sorted(bench.BENCHMARKS):
            with self.subTest(name=name):
                self.assertNotIn(bench.port_path(name).stem, sys.stdlib_module_names)
        self.assertLessEqual(bench.SHADOWING, set(bench.BENCHMARKS))

    def test_unpack_sequence_runs_upstreams_default_both_variants(self):
        # bench_all(): 400 unpackings of a tuple and of a list of 0..9 per loop
        result = subprocess.run([sys.executable, str(bench.BENCH / "unpack_sequence.py"), "1"],
                                capture_output=True, text=True, check=True, timeout=60)
        self.assertEqual(result.stdout, "unpack_sequence 1 90\n")
        self.assertGreaterEqual(bench.seconds(result.stderr), 0)


class OutputTests(unittest.TestCase):
    def test_regex_checksum_detects_broken_operation_results(self):
        namespace = runpy.run_path(str(bench.BENCH / "regex_v8.py"))
        run = namespace["bench_regex_v8"]
        globals_ = run.__globals__
        patterns = globals_["regexs"]
        expected = run(0)

        class BrokenPattern:
            def __init__(self, pattern, operation):
                self.pattern = pattern
                self.operation = operation

            def __getattr__(self, name):
                if name == self.operation:
                    if name == "search":
                        return lambda *args, **kwargs: None
                    if name == "split":
                        return lambda text: [text]
                    return lambda repl, text, **kwargs: "!" * len(text)
                return getattr(self.pattern, name)

        for operation in ("search", "split", "sub"):
            with self.subTest(entry="Pattern", operation=operation):
                broken = [BrokenPattern(pattern, operation) for pattern in patterns]
                with mock.patch.dict(globals_, regexs=broken):
                    self.assertNotEqual(run(0), expected)
        for operation, result in (("search", None), ("match", None), ("sub", "broken")):
            with self.subTest(entry="module", operation=operation):
                broken = mock.Mock(wraps=re)
                broken.IGNORECASE = re.IGNORECASE
                getattr(broken, operation).return_value = result
                with mock.patch.dict(globals_, re=broken):
                    self.assertNotEqual(run(0), expected)

    def test_generators_check_every_value_even_when_the_sum_matches(self):
        namespace = runpy.run_path(str(bench.BENCH / "generators.py"))
        run = namespace["bench_generators"]
        original = run.__globals__["tree"]

        def reordered(values):
            if len(values) == 100:
                return iter([1, 0] + list(range(2, 100)))
            return original(values)

        self.assertEqual(run(1, 100), 4950)
        with mock.patch.dict(run.__globals__, tree=reordered), self.assertRaises(AssertionError):
            run(1, 100)

    def test_comprehensions_exposes_the_complete_sorted_order(self):
        namespace = runpy.run_path(str(bench.BENCH / "comprehensions.py"))
        self.assertEqual(namespace["bench_comprehensions"](1),
                         [1, 3, 4, 5, 6, 17, 7, 19, 20, 21, 22, 23, 9, 11, 12, 13, 14, 15])

    def test_json_loads_preserves_twenty_loads_per_payload_and_checks_results(self):
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["json_loads.py", "2"]), \
                mock.patch.object(json, "loads", wraps=json.loads) as loads, \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            runpy.run_path(str(bench.BENCH / "json_loads.py"), run_name="__main__")
        self.assertEqual(loads.call_count, 2 * 3 * 20 + 3)
        self.assertIn("'username': 'collinwinter'", output.getvalue())
        self.assertIn("265867233", output.getvalue())
        broken = io.StringIO()
        with mock.patch.object(sys, "argv", ["json_loads.py", "1"]), \
                mock.patch.object(json, "loads", return_value=None), \
                contextlib.redirect_stdout(broken), contextlib.redirect_stderr(io.StringIO()):
            runpy.run_path(str(bench.BENCH / "json_loads.py"), run_name="__main__")
        self.assertEqual(broken.getvalue(), "json_loads 1\nNone\nNone\nNone\n")

    def test_json_dumps_checks_the_whole_repeated_document(self):
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["json_dumps.py", "1", "smoke"]), \
                mock.patch.object(json, "dumps", wraps=json.dumps) as dumps, \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            runpy.run_path(str(bench.BENCH / "json_dumps.py"), run_name="__main__")
        self.assertEqual(dumps.call_count, 9)
        self.assertIn('"key2": true', output.getvalue())
        with mock.patch.object(sys, "argv", ["json_dumps.py", "1", "smoke"]), \
                mock.patch.object(json, "dumps", return_value="{}"), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(AssertionError):
            runpy.run_path(str(bench.BENCH / "json_dumps.py"), run_name="__main__")

    def test_one_nonnegative_seconds_line_is_required(self):
        self.assertEqual(bench.seconds("warning\nseconds 0.25\n"), 0.25)
        for stderr in ("", "seconds 1\nseconds 2\n", "seconds -1\n", "seconds nan\n", "seconds x\n"):
            with self.subTest(stderr=stderr), self.assertRaises(ValueError):
                bench.seconds(stderr)

    def test_output_must_be_cpythons(self):
        code = "import sys; print('result 1'); print('seconds 0.5', file=sys.stderr)"
        command = [sys.executable, "-c", code]
        record = bench.run(command, dict(os.environ), 30, "result 1\n")
        self.assertEqual(record["loop_s"], 0.5)
        self.assertGreaterEqual(record["cpu_s"], 0)
        with self.assertRaisesRegex(ValueError, "differs"):
            bench.run(command, dict(os.environ), 30, "result 2\n")

    def test_conditions_name_the_widest_spread_and_least_cpu_share(self):
        results = [{"name": "a", "summary": {"jit": {"wall_spread": 0.2, "cpu_share_min": 0.9},
                                             "aot": {"wall_spread": 0.6, "cpu_share_min": 0.95}}},
                   {"name": "b", "summary": {"jit": {"wall_spread": 0.1, "cpu_share_min": 0.5}}}]
        self.assertEqual(bench.conditions(results), {"wall_spread": {"value": 0.6, "where": "a aot"},
                                                     "cpu_share_min": {"value": 0.5, "where": "b jit"}})


class RecordTests(unittest.TestCase):
    def test_pytest_correctness_suite_covers_every_delivered_benchmark(self):
        imported = set()
        cases = []
        for path in sorted((bench.BENCH / "pytest").glob("test_*.py")):
            source = path.read_text()
            for node in ast.parse(source).body:
                if isinstance(node, ast.Import):
                    imported.update(alias.name for alias in node.names)
            cases.extend(generate(source, path.name).cases)
        modules = {bench.port_path(name).stem for name in bench.BENCHMARKS}
        self.assertEqual(imported & modules, modules)
        self.assertEqual(len(cases), 52)
        self.assertEqual(len(set(cases)), len(cases))

    def test_pytest_correctness_suite_matches_original_pytest(self):
        with tempfile.TemporaryDirectory(prefix="pyperformance-pytest-") as temporary:
            env = os.environ.copy()
            env["PYTHONPATH"] = str(bench.BENCH)
            result = subprocess.run([
                sys.executable, str(bench.ROOT / "tools/pytest_native.py"),
                str(bench.BENCH / "pytest"), "--mode", "python", "--compare",
                "--work-dir", temporary,
            ], cwd=bench.ROOT, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("pytest collection and phase outcomes match", result.stdout)

    def test_ports_tables_and_files_agree(self):
        self.assertEqual(set(bench.BENCH.glob("*.py")), {bench.port_path(n) for n in bench.BENCHMARKS})
        self.assertLessEqual(set(bench.BENCHMARKS), set(bench.UPSTREAM))
        self.assertEqual(set(bench.CENSUS_CALLS), set(bench.UPSTREAM))
        for name in bench.BENCHMARKS:
            text = bench.port_path(name).read_text()
            self.assertIn("Pystachy port: a deterministic main replaces pyperf.Runner", text, name)
            self.assertNotIn("import pyperf", text, name)

    def test_regex_record_holds_one_regex_a_line(self):
        lines = bench.REGEX_RECORD.read_text(encoding="utf-8").split("\n")
        self.assertEqual(lines.pop(), "")
        self.assertEqual(len(lines), 4267)
        kinds = {"s": 0, "p": 0}
        for line in lines:
            kind, flags, regex = line.split("\t")
            kinds[kind] += 1
            self.assertEqual(re.compile(regex, int(flags)).pattern, regex)
        self.assertEqual(kinds, {"s": 2797, "p": 1470})

    def test_regex_capture_records_strings_and_compiled_patterns(self):
        source = (b"import re\nimport pyperf\n\n\ndef capture_regexes():\n    regexes = []\n    real = re.compile\n\n"
                  b"    def capture(regex, flags=0):\n        regexes.append((regex, flags))\n"
                  b"        return real(regex, flags)\n    re.compile = capture\n    try:\n        import bm_regex_effbot\n"
                  b"    finally:\n        re.compile = real\n    return regexes\n")
        helper = b"import re\np = re.compile('a(b)', re.I)\nre.compile(p)\nre.compile('x|y')\n"
        with mock.patch.dict(bench.REGEX_HELPERS, {"bm_regex_effbot.py": bench.digest(helper)}, clear=True):
            self.assertEqual(bench.regex_capture(source, {"bm_regex_effbot.py": helper}, 60),
                             "s\t2\ta(b)\np\t34\ta(b)\ns\t0\tx|y\n")
            with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                bench.regex_capture(source, {"bm_regex_effbot.py": helper + b"\n"}, 60)
        tabbed = helper.replace(b"'x|y'", b"'x\\ty'")
        with mock.patch.dict(bench.REGEX_HELPERS, {"bm_regex_effbot.py": bench.digest(tabbed)}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "a regex that a line cannot hold"):
                bench.regex_capture(source, {"bm_regex_effbot.py": tabbed}, 60)

    def test_census_fails_where_the_regex_record_differs(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bm_regex_compile" / "run_benchmark.py"
            source.parent.mkdir()
            source.write_text(CensusTests.UPSTREAM)
            for name in bench.REGEX_HELPERS:
                (source.parent / name).write_text("")
            args = SimpleNamespace(census=tmp, timeout=1)
            port = bench.port_path("regex_compile").read_text()
            with mock.patch.dict(bench.UPSTREAM, {"regex_compile": bench.digest(source.read_bytes())}, clear=True), \
                    mock.patch.object(bench, "upstream_timed_part", return_value=(["bench_regex_compile"], [])), \
                    mock.patch.object(bench, "unmarked_hunks", return_value=[]), \
                    mock.patch.object(bench.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")), \
                    mock.patch.object(bench, "regex_capture", return_value="s\t0\tx\n") as capture, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as errors:
                report, valid = bench.census(args, ["compiler"], {})
                self.assertFalse(valid)
                self.assertFalse(report["regex_record"]["matches"])
                self.assertIn("is not what the pinned sources capture", errors.getvalue())
                capture.return_value = bench.REGEX_RECORD.read_text(encoding="utf-8")
                report, valid = bench.census(args, ["compiler"], {})
                self.assertTrue(valid)
                self.assertEqual(report["regex_record"]["regexes"], 4267)
            self.assertIn("data/regex_compile.txt", port)

    def test_readme_links_the_authoritative_manifest(self):
        readme = (bench.BENCH / "README.md").read_text()
        self.assertIn(bench.SDIST_SHA256, readme)
        # Source hashes and delivery status live in the controller, not in the
        # historical first-error tables, which may mention a source more than once.
        self.assertIn("[`UPSTREAM` map](../../tools/bench_pyperformance.py)", readme)
        self.assertIn("`BENCHMARKS` map", readme)

    def test_manifest_hashes_are_complete_sha256_values(self):
        self.assertRegex(bench.SDIST_SHA256, r"\A[0-9a-f]{64}\Z")
        self.assertEqual(len(set(bench.UPSTREAM.values())), len(bench.UPSTREAM))
        for name, sha in bench.UPSTREAM.items():
            self.assertRegex(sha, r"\A[0-9a-f]{64}\Z", name)


class ByteBpeShowcaseTests(unittest.TestCase):
    """The showcase must reject bad evidence before reporting acceleration."""

    @classmethod
    def setUpClass(cls):
        cls.showcase = SimpleNamespace(**runpy.run_path(
            str(bench.ROOT / "examples/byte_bpe/benchmark.py")))

    def test_original_kernel_is_pinned_and_distinct_from_adaptation(self):
        source = self.showcase.original_module()
        self.assertIn("enumerate(zip(parts[:-1], parts[1:]))", source)
        self.assertIn('decode("utf-8", errors="replace")', source)
        self.assertNotIn("Pystachy port:", source)
        namespace = {}
        exec(compile(source, "upstream-byte-bpe", "exec"), namespace)
        self.assertEqual(namespace["BPE_PATTERN"], self.showcase.PATTERN)
        tokenizer = namespace["SimpleBytePairEncoding"].train("banana banana", 260, self.showcase.PATTERN)
        self.assertEqual(tokenizer.decode(tokenizer.encode("日本語 🦉\tÆ É Ġ\n")), "日本語 🦉\tÆ É Ġ\n")

    def test_pristine_source_corruption_is_rejected(self):
        with mock.patch.dict(self.showcase.original_module.__globals__, UPSTREAM_SHA256="wrong"):
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                self.showcase.original_module()

    def test_stage_timings_require_complete_finite_positive_rows(self):
        valid = "train 1.0\nencode 0.25\ndecode 0.01\n"
        self.assertEqual(self.showcase.parse_times(valid), {"train": 1.0, "encode": 0.25, "decode": 0.01})
        for bad in ("", valid + "decode 1\n", valid.replace("encode", "train"),
                    valid.replace("0.25", "nan"), valid.replace("0.25", "inf"),
                    valid.replace("0.25", "-1"), valid.replace("0.25", "0")):
            with self.subTest(stderr=bad), self.assertRaises(ValueError):
                self.showcase.parse_times(bad)

    def test_exact_output_mismatch_is_rejected(self):
        record = {"stdout": "wrong token order", "stderr": "train 1\nencode 2\ndecode 3\n"}
        with self.assertRaisesRegex(ValueError, "differs from original CPython"):
            self.showcase.checked_sample(record, "complete ordered output", 1, 1)

    def test_stage_normalization_and_small_values_keep_precision(self):
        record = {"stdout": "same", "stderr": "train 1\nencode 0.0000001\ndecode 0.0000002\n",
                  "wall_seconds": 2.0}
        sample = self.showcase.checked_sample(record, "same", 5, 10)
        self.assertEqual(sample["encode_seconds"], 0.00000002)
        self.assertEqual(sample["decode_seconds"], 0.00000002)
        self.assertNotIn("stdout", sample)

    def test_bad_controller_arguments_fail_before_measurement(self):
        for arguments in (["--processes", "0"], ["--encode-loops", "0"], ["--decode-loops", "-1"],
                          ["--timeout", "nan"], ["--timeout", "inf"], ["--compiler", ""]):
            with self.subTest(arguments=arguments), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit) as error:
                self.showcase.main(arguments)
            self.assertEqual(error.exception.code, 2)

    def test_failed_run_replaces_old_success_report(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "result.json"
            report.write_text('{"status": "passed"}')
            with mock.patch.dict(self.showcase.main.__globals__, CORPUS_SHA256="wrong"):
                with self.assertRaisesRegex(ValueError, "corpus SHA-256 mismatch"):
                    self.showcase.main(["--compiler", sys.executable, "--json", str(report)])
            self.assertEqual(json.loads(report.read_text())["status"], "failed")

    def test_memory_sampler_resolves_our_child_in_nested_pid_namespace(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = Path(directory)
            wrong = proc / "6"
            wrong.mkdir()
            (wrong / "status").write_text("PPid:\t1\nNSpid:\t6\nVmHWM:\t99999 kB\n")
            child = proc / "333681"
            child.mkdir()
            (child / "status").write_text("PPid:\t333680\nNSpid:\t333681\t6\nVmHWM:\t4964 kB\n")
            self.assertEqual(self.showcase.process_directory(6, proc, 333680), child)
            self.assertIsNone(self.showcase.process_directory(7, proc, 333680))


class ArgumentTests(unittest.TestCase):
    def test_invalid_settings_fail_before_execution(self):
        for arguments in (["--runs", "0"], ["--timeout", "inf"], ["--timeout", "-1"], ["--compiler", ""],
                          ["--benchmarks", "sqlite_synth"], ["--benchmarks", "xml_etree"]):
            with self.subTest(arguments=arguments), mock.patch.object(bench, "execute") as execute:
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                    bench.main(arguments)
                self.assertEqual(caught.exception.code, 2)
                execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
