"""Exercise the real verification shell's suite shards with deterministic compiler/test doubles:
CPython-hosted, native, opt-off, python-free and UBSan (the GC shards have tools/test_verify_gc.py)."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import merge_verification
from test_verify_case_weights import reference_shards
from verify_doubles import SCRIPTS, STAGE, copy_scripts

ROOT = Path(__file__).resolve().parent.parent
# (seven cases: each of the seven UBSan shards holds one, since an empty shard fails)
CASES = ["tests/programs/x/example.py", "tests/programs/x/syntax_example.py", "tests/deviations/example.py",
         "tests/deviations/other.py", "tests/deviations/third.py", "tests/errors/x/example.py",
         "tests/errors/x/syntax_example.py"]
# the fixture's tests/case_weights.txt (tests/errors/x/syntax_example.py takes the rejections' default),
# by which tests/corpus.sh's corpus_shard balances the shards
WEIGHTS = {"tests/programs/x/example.py": 5000, "tests/programs/x/syntax_example.py": 3000,
           "tests/deviations/example.py": 2000, "tests/deviations/other.py": 1500, "tests/deviations/third.py": 1200,
           "tests/errors/x/example.py": 10}
DEFAULTS = {"program": 1000, "rejection": 10}
# group, its suite step, the modes it reports, and the modes of each tests/run.sh run that makes its checks
SHARDS = [("native-0", "tests-native-0", ["jit", "aot"], ["jit aot"]),
          ("native-1", "tests-native-1", ["jit", "aot"], ["jit aot"]),
          ("native-2", "tests-native-2", ["jit", "aot"], ["jit aot"]),
          ("opt-off-0", "tests-opt-off-0", ["jit", "aot"], ["jit aot"]),
          ("opt-off-1", "tests-opt-off-1", ["jit", "aot"], ["jit aot"]),
          ("opt-off-2", "tests-opt-off-2", ["jit", "aot"], ["jit aot"]),
          ("python-free-0", "python-free-0", None, ["jit aot"]), ("python-free-1", "python-free-1", None, ["jit aot"]),
          ("python-free-2", "python-free-2", None, ["jit aot"]),
          ("python-free-3", "python-free-3", None, ["jit aot"]),
          ("python-free-4", "python-free-4", None, ["jit aot"]),
          ("python-free-5", "python-free-5", None, ["jit aot"]),
          ("ubsan-0", "ubsan-0", ["aot", "jit"], ["aot", "jit"]), ("ubsan-1", "ubsan-1", ["aot", "jit"], ["aot", "jit"]),
          ("ubsan-2", "ubsan-2", ["aot", "jit"], ["aot", "jit"]),
          ("ubsan-3", "ubsan-3", ["aot", "jit"], ["aot", "jit"]),
          ("ubsan-4", "ubsan-4", ["aot", "jit"], ["aot", "jit"]),
          ("ubsan-5", "ubsan-5", ["aot", "jit"], ["aot", "jit"]),
          ("ubsan-6", "ubsan-6", ["aot", "jit"], ["aot", "jit"])]
# how many shards each suite has: the group kind-I runs shard I
SHARD_COUNTS = {"native": 3, "opt-off": 3, "python-free": 6, "ubsan": 7}
# the kinds of program the hosted sample holds the first of (tests/verify.sh's hosted_strata): a source
# and the sidecar that make one
STRATA = [("ffi", "import ffi\n", None), ("full", "# fixture\n", ".full"), ("in", "# fixture\n", ".in"),
          ("path", "# fixture\n", ".path"), ("sigint", "import os\nos.system('kill -INT $PPID')\n", None)]


def checks(cases, modes):
    """tests/verify.sh's checks of these fixture cases in a tests/run.sh run of these modes."""
    total = 0
    for case in cases:
        total += 1 if "/errors/" in case else len(modes.split())
        total += case.endswith("syntax_example.py")   # (both syntax cases have a check of their own)
    return total


def shard(kind, index):
    """The fixture cases of shard INDEX of KIND's suite, heaviest first."""
    return reference_shards(CASES, WEIGHTS, DEFAULTS, SHARD_COUNTS[kind])[0][index]
# the LLVM tools python-free links into its PATH (doubles: only clang is called)
LLVM_TOOLS = ("clang", "opt", "lli", "llvm-link", "llvm-as")


class ShardVerificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("tests", "tests/programs", "tests/programs/x", "tests/deviations", "tests/errors",
                     "tests/errors/x", "src", "lib", "ryu", "mpz", "runtime_py", "bin", "tools"):
            (self.root / name).mkdir()
        copy_scripts(self.root, (*SCRIPTS, "tools/ci_sample.py"))
        for name in ("pystachy.py", "runtime.py", "runtime.c", "tests/programs/x/example.py",
                     "tests/programs/x/syntax_example.py", "tests/deviations/example.py", "tests/deviations/other.py",
                     "tests/deviations/third.py"):
            (self.root / name).write_text("# fixture\n")
        (self.root / "tests/errors/x/example.py").write_text("# error: mock rejection\n")
        (self.root / "tests/case_weights.txt").write_text(
            "".join(f"{weight} {case}\n" for case, weight in WEIGHTS.items()) + "default rejection 10\n")
        (self.root / "tests/errors/x/syntax_example.py").write_text("# error: syntax_example.py: mock syntax\n")
        compiler = self.root / "bin/compiler"
        compiler.write_text(f"#!{sys.executable}\n" + STAGE + '''import json
import os
from pathlib import Path
import signal
import sys
args = sys.argv[1:]
if args and args[0] == "tools/ci_sample.py":
    os.execv(sys.executable, [sys.executable, *args])
if args[:2] in (["-I", "tools/compiler_state_backout.py"], ["-I", "tools/inference_restarts.py"]):
    # (the back-out check and the restart oracle: they record the cases in the order given)
    tool = args[1].split("/")[1].removesuffix(".py")
    options = {"--jobs", "--report", "--oracle", "--counts"}
    cases, i = [], 2
    while i < len(args):
        if args[i] in options:
            i += 2
        elif args[i] == "--all":
            i += 1
        else:
            cases.append(args[i]); i += 1
    with open(f"{tool}-cases", "w") as out:
        out.write("".join(case + "\\n" for case in cases))
    n = len(cases)
    failed = Path("mock-mode").read_text() == f"{tool}-failure"
    if tool == "compiler_state_backout":
        same = n - 1 if failed else n
        Path(args[args.index("--report") + 1]).write_text(json.dumps({"programs": n, "jobs": 4, "plain_seconds": 0.0,
            "modes": {mode: {"programs": n, "same": same, "backouts": 1, "seconds": 0.0} for mode in ("bodies", "admit", "decl")}}))
    else:
        Path(args[args.index("--oracle") + 1]).write_text("{}\\n")
        Path(args[args.index("--counts") + 1]).write_text(json.dumps({"programs": n, "restarted": 0, "rejected": 0,
                                                                      "same": 0, "unfinished": 0}))
    sys.exit(1 if failed else 0)
if args and args[0] == "tools/scaling.py":
    if args[1:4] != ["--check", "--ops", "-x"] or args[args.index("-n") + 1] != "500,1000":
        sys.exit(9)
    print("| calls | 500 | mock |\\n| calls | 1000 | mock |")
    sys.exit(1 if Path("mock-mode").read_text() == "scaling-failure" else 0)
if args == ["-"]:
    os.execv(sys.executable, [sys.executable, "-"])
if args == ["--version"]:
    print("mock compiler")
    sys.exit(0)
if args and args[0] == "-c":  # (the hosted step's py_compile of the compiler's modules)
    if "selected_cases" in args[1]:
        os.execv(sys.executable, [sys.executable, *args])
    sys.exit(0)
hosted = args[:2] == ["-m", "pystachy"]  # (tests-cpython's: $PY -m pystachy)
if hosted:
    args = args[2:]
if not args:  # (tools/irsame.sh asks the usage whether rt exists)
    print("usage: pystachy run FILE.py\\n       pystachy rt runtime.py [-o OUT.ll]", file=sys.stderr)
    sys.exit(2)
if args[0] in ("ir", "rt", "check") and args[1].startswith("tests/"):  # (a case of the corpus)
    case = args[1]
    mode = Path("mock-mode").read_text() if Path("mock-mode").exists() else ""
    target = {"ir": "tests/programs/x/example.py", "check": "tests/programs/x/syntax_example.py"}.get(args[0])
    differs = " (hosted)" if hosted and case == target and mode == f"hosted-{args[0]}-differs" else ""
    if "/errors/" in case:
        print(f"{case}:1: error: mock rejection", file=sys.stderr)
        sys.exit(1)
    if args[0] == "check":
        print(differs, end="")
    else:
        Path(args[args.index("-o") + 1]).write_text(f"IR of {case}{differs}\\n")
    sys.exit(0)
if args[0] == "pystachy.py":
    args = args[1:]
# (a rebuild whose background job dies before it writes its status: its step must fail)
if (args[:2] == ["build", "pystachy.py"] and args[args.index("-o") + 1].endswith(("/pystachy-nopy", "/pystachy-ubsan"))
        and Path("mock-mode").read_text() == "rebuild-killed"):
    os.kill(os.getppid(), signal.SIGKILL)
    sys.exit(9)
# (stage 3's attempts: tools/self_compile_once.sh requires one)
restarts = Path("mock-mode").exists() and Path("mock-mode").read_text() == "restarts"
stage(args, attempts=3 if restarts else 1)
if args[0] == "build":
    if os.environ.get("PYSTACHY_HOME"):  # (a rebuild writes the runtime to its home's cache)
        cache = Path(os.environ["PYSTACHY_HOME"]) / "build"
        cache.mkdir(exist_ok=True)
        sanitized = "-fsanitize=undefined" in os.environ.get("PYSTACHY_CFLAGS", "")
        mark = "__ubsan_handle" if sanitized and os.environ.get("VERIFY_MOCK_MODE") != "plain-runtime" else ""
        (cache / "runtime-mock.bc").write_text(f"bitcode {mark}\\n")
''')
        compiler.chmod(0o755)
        for tool in LLVM_TOOLS:
            double = self.root / "bin" / tool
            double.write_text(f"#!{sys.executable}\n" + '''from pathlib import Path
import sys
args = sys.argv[1:]
if args and args[0].startswith("-print-file-name="):
    print()  # (no UBSan runtime to preload in the doubles)
elif "-o" in args:
    sys.stdin.read()
    Path(args[args.index("-o") + 1]).write_text("probe")
else:
    print("mock LLVM 18")
''')
            double.chmod(0o755)
        suite = self.root / "tests/run.sh"
        suite.write_text('''#!/bin/sh
compiler=$1; mode=$2; shift 2
echo "suite: $compiler $mode${PYSTACHY_OPT:+ PYSTACHY_OPT=$PYSTACHY_OPT}"
case "$compiler $mode" in
  *" -m pystachy jit aot") m=2 ;;
  */pystachy2" jit aot") [ -z "$PYSTACHY_CFLAGS" ] || exit 9; m=2 ;;
  */pystachy-nopy" jit aot") [ -z "$PYSTACHY_CFLAGS" ] && [ -z "$PY" ] || exit 9; m=2 ;;
  */pystachy-ubsan" aot") case $PYSTACHY_CFLAGS in *-fsanitize=undefined*) ;; *) exit 9 ;; esac; m=1 ;;
  */pystachy2" jit")
    if [ "$VERIFY_PROFILE" != pr ]; then
      case $UBSAN_OPTIONS in *handle_segv=0*) ;; *) exit 9 ;; esac
    fi
    m=1 ;;
  */pystachy2" aot") [ "$VERIFY_PROFILE" = pr ] || exit 9; m=1 ;;
  *) echo "unexpected suite: $compiler $mode"; exit 9 ;;
esac
[ $# -gt 0 ] || exit 9
checks=0
for file; do
  echo "selected: $file"
  case "$file" in
    tests/programs/x/example.py|tests/deviations/example.py|tests/deviations/other.py|tests/deviations/third.py|tests/programs/[as]/*.py) checks=$((checks + m)) ;;
    tests/programs/x/syntax_example.py) checks=$((checks + m + 1)) ;;
    tests/errors/x/example.py) checks=$((checks + 1)) ;;
    tests/errors/x/syntax_example.py) checks=$((checks + 2)) ;;
    *) exit 9 ;;
  esac
done
# (from a file: python-free runs the suite in an empty environment)
case $(cat mock-mode) in
  suite-failure) echo "$((checks - 1)) passed, 1 failed"; exit 1 ;;
  short-suite) echo "$((checks - 1)) passed, 0 failed" ;;
  *) echo "$checks passed, 0 failed" ;;
esac
''')
        suite.chmod(0o755)
        # (a PR's opt-in row runs runtime-cache: tests/cache.sh's 113 native and 104 hosted checks)
        cache = self.root / "tests/cache.sh"
        cache.write_text(f"#!{sys.executable}\nimport sys\n"
                         'print(113 if sys.argv[1].endswith("/pystachy2") else 104, "passed, 0 failed")\n')
        cache.chmod(0o755)
        self.env = {**os.environ, "PY": str(compiler), "LC_ALL": "C.UTF-8", "PYSTACHY_LLVM": str(self.root / "bin"),
                    "PATH": str(self.root / "bin") + os.pathsep + os.environ["PATH"]}

    def run_group(self, group, mode="pass", profile="full"):
        (self.root / "mock-mode").write_text(mode)
        result = subprocess.run(["sh", "tests/verify.sh", group], cwd=self.root,
                                env={**self.env, "VERIFY_MOCK_MODE": mode, "VERIFY_PROFILE": profile, "CI_BASE_SHA": ""},
                                text=True, capture_output=True, timeout=60)
        report = json.loads((self.root / "build/verification.json").read_text())
        logs = {step["name"]: (self.root / step["log"]).read_text() for step in report["steps"]}
        return result, report, logs

    def test_bootstrap_fails_when_stage3_needs_more_than_one_inference_attempt(self):
        result, report, logs = self.run_group("bootstrap", mode="restarts")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([(step["name"], step["result"]) for step in report["steps"]], [("bootstrap", "fail")])
        self.assertIn("took 3 type-inference attempts", logs["bootstrap"])
        self.assertNotIn("fixed point", logs["bootstrap"])
        result, report, logs = self.run_group("bootstrap")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report["steps"][0]["result"], "pass")

    def selected(self, log):
        return [line.removeprefix("selected: ") for line in log.splitlines() if line.startswith("selected: ")]

    def test_pr_native_modes_run_four_jit_and_four_aot_quarters_with_exact_counts(self):
        pairs = []
        for mode, count in merge_verification.PR_NATIVE_SHARDS.items():
            shards = reference_shards(CASES, WEIGHTS, DEFAULTS, count)[0]
            for index in range(count):
                name = f"tests-native-{mode}-{index}"
                with self.subTest(step=name):
                    # (each quarter alone, as its local alias runs it; the CI groups below hold them)
                    result, report, logs = self.run_group(name, profile="pr")
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual([step["name"] for step in report["steps"]], ["bootstrap", name])
                    step = report["steps"][1]
                    self.assertEqual(step["modes"], [mode])
                    self.assertEqual(step["compiler"], "stage2")
                    self.assertEqual((step["shard_index"], step["shard_count"]), (index, count))
                    self.assertEqual(step["selected_cases"], shards[index])
                    self.assertEqual(self.selected(logs[name]), shards[index])
                    self.assertEqual((step["passed"], step["failed"], step["expected"]),
                                     (checks(shards[index], mode), 0, checks(shards[index], mode)))
                    self.assertIn(f"/pystachy2 {mode}\n", logs[name])
                    pairs.extend((case, mode) for case in shards[index])
                    for failure in ("suite-failure", "short-suite"):
                        failed, failed_report, _ = self.run_group(name, failure, profile="pr")
                        self.assertNotEqual(failed.returncode, 0)
                        self.assertEqual(failed_report["result"], "fail")
        self.assertCountEqual(pairs, [(case, mode) for case in CASES for mode in ("jit", "aot")])
        # every quarter in exactly one CI group, and no CI group named after a step
        plan = subprocess.run(["sh", "tests/verify.sh", "--list"], cwd=self.root, env={**self.env, "VERIFY_PROFILE": "pr"},
                              text=True, capture_output=True, check=True).stdout
        groups = {line.split()[0]: line.split()[1:] for line in plan.splitlines()}
        native = sorted(step for group, steps in groups.items() if group != "all"
                        for step in steps if step.startswith("tests-native-"))
        self.assertEqual(native, sorted(merge_verification.PR_NATIVE_STEPS))
        self.assertFalse([group for group in groups if group.startswith("tests-")])

    def test_pr_native_aot_workers_run_their_quarters_and_the_steps_beside_them(self):
        shards = reference_shards(CASES, WEIGHTS, DEFAULTS, 4)[0]
        # (the plans: the third quarter beside the PR sample's opt-in checks, the fourth beside its JIT
        # GC suite and back-out half, and runtime-cache's two lanes in opt-in)
        listed = subprocess.run(["sh", "tests/verify.sh", "--list"], cwd=ROOT, env={**os.environ, "VERIFY_PROFILE": "pr"},
                                text=True, capture_output=True, timeout=60, check=True)
        plans = {line.split()[0]: line.split()[1:] for line in listed.stdout.splitlines()}
        self.assertEqual(plans["native-aot-2"], ["bootstrap", "tests-native-aot-2", "dynany-optin-0", "python-int-optin-0"])
        self.assertEqual(plans["native-aot-3"], ["bootstrap", "tests-native-aot-3", "gc-jit-0", "backout-0"])
        self.assertEqual(plans["opt-in"][:2], ["bootstrap", "runtime-cache"])
        # (this fixture's compiler runs neither the opt-in nor the GC suites, whose own tests run them:
        # its plans keep the quarters and the steps checked here)
        script = self.root / "tests/verify.sh"
        text = script.read_text()
        for old, new in (("native-aot-2) echo 'bootstrap tests-native-aot-2 dynany-optin-0 python-int-optin-0'",
                          "native-aot-2) echo 'bootstrap tests-native-aot-2'"),
                         ("native-aot-3) echo 'bootstrap tests-native-aot-3 gc-jit-0 backout-0'",
                          "native-aot-3) echo 'bootstrap tests-native-aot-3 backout-0'"),
                         ("opt-in) echo 'bootstrap runtime-cache annotation-widening scaling-1'",
                          "opt-in) echo 'bootstrap runtime-cache'")):
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        script.write_text(text)
        result, report, logs = self.run_group("native-aot-2", profile="pr")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([step["name"] for step in report["steps"]], ["bootstrap", "tests-native-aot-2"])
        self.assertEqual(report["steps"][1]["selected_cases"], shards[2])
        # (opt-in runs runtime-cache: tests/cache.sh's 113 native and 104 hosted checks)
        result, report, logs = self.run_group("opt-in", profile="pr")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([step["name"] for step in report["steps"]], ["bootstrap", "runtime-cache"])
        cache_step = report["steps"][-1]
        self.assertEqual((cache_step["result"], cache_step["passed"], cache_step["expected"]), ("pass", 217, 217))
        self.assertEqual(cache_step["compilers"], ["stage2", "CPython-hosted"])
        # (the fourth's runs the back-out check and the restart oracle on the PR sample's first half)
        result, report, logs = self.run_group("native-aot-3", profile="pr")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([step["name"] for step in report["steps"]], ["bootstrap", "tests-native-aot-3", "backout-0"])
        self.assertEqual(report["steps"][1]["selected_cases"], shards[3])
        sample = (self.root / "build/verify/pr-cases.log").read_text().splitlines()
        backout = report["steps"][-1]
        self.assertEqual((backout["shard_index"], backout["shard_count"]), (0, 2))
        self.assertEqual(backout["selected_cases"], sample[0::2])
        self.assertEqual((backout["cases"], backout["backout"]["programs"], backout["oracle"]["programs"]),
                         (len(sample[0::2]),) * 3)
        # (both tools take the half heaviest first, by the table's weights, then in its order)
        heaviest = sorted(sample[0::2], key=lambda case: -WEIGHTS.get(case, 0))
        for tool in ("compiler_state_backout", "inference_restarts"):
            self.assertEqual((self.root / f"{tool}-cases").read_text().splitlines(), heaviest, tool)
        for failure in ("suite-failure", "compiler_state_backout-failure", "inference_restarts-failure"):
            with self.subTest(failure=failure):
                failed, failed_report, _ = self.run_group("native-aot-3", failure, profile="pr")
                self.assertNotEqual(failed.returncode, 0)
                self.assertEqual(failed_report["result"], "fail")
                results = {step["name"]: step["result"] for step in failed_report["steps"]}
                self.assertEqual(results["backout-0"], "pass" if failure == "suite-failure" else "fail")

    def test_a_rebuild_that_dies_in_the_background_fails_its_step(self):
        # (python-free and ubsan start their rebuilds as background jobs when gc-self is not in the group)
        for group in ("python-free-0", "ubsan-0"):
            with self.subTest(group=group):
                result, report, logs = self.run_group(group)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertGreater(report["steps"][1]["rebuild_seconds"], 0)
                result, report, logs = self.run_group(group, "rebuild-killed")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual([(step["name"], step["result"]) for step in report["steps"]],
                                 [("bootstrap", "pass"), (group, "fail")])
                self.assertFalse((self.root / "build/verify" / ("python-free.status" if group.startswith("python")
                                                                else "ubsan.status")).exists())

    def test_each_shard_runs_its_share_of_the_corpus(self):
        observed = {}
        for group, name, modes, runs in SHARDS:
            with self.subTest(group=group):
                result, report, logs = self.run_group(group)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(report["result"], "pass")
                self.assertEqual([step["name"] for step in report["steps"]], ["bootstrap", name])
                step = report["steps"][-1]
                kind, index = group.rsplit("-", 1)[0], int(group[-1])
                cases = shard(kind, index)
                count = sum(checks(cases, run) for run in runs)
                self.assertEqual((step["passed"], step["failed"], step["expected"]), (count, 0, count))
                if modes:
                    self.assertEqual(step["modes"], modes)
                shards = SHARD_COUNTS[kind]
                self.assertEqual((step["shard_index"], step["shard_count"]), (index, shards))
                # (heaviest first: the order tests/run.sh's workers take them in)
                self.assertEqual(self.selected(logs[name]), cases * len(runs))
                if group.startswith(("ubsan", "python-free")):
                    self.assertTrue(step["ir_identical"])
                if group.startswith("python-free"):
                    self.assertFalse(step["python_on_path"])
                # (opt-off alone runs with the IR passes off)
                self.assertEqual("PYSTACHY_OPT=-all" in logs[name], group.startswith("opt-off"))
                if group.startswith("opt-off"):
                    self.assertEqual(step["PYSTACHY_OPT"], ["-all"])
                self.assertEqual(report["sources"]["suite_checks"], 14)  # (CASES's checks in JIT and AOT)
                observed[group] = cases
        for kind, shards in SHARD_COUNTS.items():
            parts = [observed[f"{kind}-{index}"] for index in range(shards)]
            self.assertEqual(sum(map(len, parts)), len(set().union(*parts)))  # disjoint
            self.assertCountEqual([case for part in parts for case in part], CASES)

    def test_local_aliases_run_all_their_shards(self):
        for group, prefix, total in (("native", "tests-native", 14),
                                     ("opt-off", "tests-opt-off", 14), ("python-free", "python-free", 14),
                                     ("ubsan", "ubsan", 18)):
            steps = [f"{prefix}-{index}" for index in range(SHARD_COUNTS[group])]
            with self.subTest(group=group):
                result, report, _ = self.run_group(group)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual([step["name"] for step in report["steps"]], ["bootstrap", *steps])
                self.assertEqual(sum(step["expected"] for step in report["steps"][1:]), total)

    def test_failed_and_incomplete_shards_cannot_pass(self):
        for group, _, _, _ in SHARDS:
            for failure in ("suite-failure", "short-suite"):
                with self.subTest(group=group, failure=failure):
                    result, report, _ = self.run_group(group, failure)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(report["result"], "fail")
                    self.assertEqual(report["steps"][-1]["result"], "fail")

    def add_strata(self, *omit):
        """Programs of each kind the hosted sample holds one of (tests/verify.sh's hosted_strata), but
        those of the kinds OMIT, and one more of each, later in C order; a plain program first."""
        shutil.copy(ROOT / "tests/prepare_path.sh", self.root / "tests/prepare_path.sh")
        (self.root / "tests/programs/a").mkdir(exist_ok=True)
        (self.root / "tests/programs/s").mkdir(exist_ok=True)
        (self.root / "tests/programs/a/plain.py").write_text("# fixture\n")
        for prefix in ("", "z"):
            for kind, source, sidecar in STRATA:
                if kind not in omit:
                    case = self.root / "tests/programs/s" / f"{prefix}{kind}.py"
                    case.write_text(source)
                    if sidecar:
                        case.with_suffix(sidecar).write_text("tests\n")
        # (a rejection of every kind is none's program: it never runs)
        decoy = self.root / "tests/errors/x/decoy.py"
        decoy.write_text("# error: mock rejection\nimport ffi  # kill -INT\n")
        for sidecar in (".full", ".in", ".path"):
            decoy.with_suffix(sidecar).write_text("tests\n")

    def run_hosted(self, mode="pass"):
        """Both halves of the IR oracle, a job each: their results, reports, logs and case lists."""
        results, reports, logs, files = [], {}, {}, {}
        for group in ("hosted", "hosted-1"):
            result, reports[group], group_logs = self.run_group(group, mode)
            results.append(result)
            logs.update(group_logs)
            # (each run starts from an empty build/verify)
            for name in ("tests-cpython-cases.log", "tests-cpython-ir-cases.log", "tests-cpython-1-cases.log"):
                path = self.root / "build/verify" / name
                if path.exists():
                    files[name] = path.read_text()
        return results, reports, logs, files

    def test_hosted_compares_every_case_with_stage2_and_runs_its_sample(self):
        self.add_strata()
        results, reports, logs, files = self.run_hosted()
        for result in results:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = reports["hosted"]
        self.assertEqual([step["name"] for step in report["steps"]], ["bootstrap", "tests-cpython"])
        self.assertEqual([step["name"] for step in reports["hosted-1"]["steps"]], ["bootstrap", "tests-cpython-1"])
        step, other = report["steps"][1], reports["hosted-1"]["steps"][1]
        # every case's IR, messages and status (tools/irsame.sh) in two disjoint halves, both syntax cases'
        # check (tools/irsame.sh --check), and end to end, JIT and AOT, shard 0 of 64 (the plain program
        # alone here) and the first program of each kind
        cases = len(CASES) + 1 + 2 * len(STRATA) + 1
        halves = ((cases + 1) // 2, cases // 2)
        self.assertEqual((step["ir_cases"], step["ir_identical"], step["check_cases"], step["check_identical"]),
                         (halves[0], True, 2, True))
        self.assertEqual((other["ir_cases"], other["ir_identical"], other["reference"], other["result"]),
                         (halves[1], True, "stage2", "pass"))
        self.assertEqual([(part["ir_shard_index"], part["ir_shard_count"]) for part in (step, other)], [(0, 2), (1, 2)])
        self.assertEqual(halves, tuple(merge_verification.hosted_ir_cases(cases, index) for index in (0, 1)))
        # (the halves are the corpus's cases at even and odd positions: together each case once)
        parts = [files[name].splitlines() for name in ("tests-cpython-ir-cases.log", "tests-cpython-1-cases.log")]
        whole = files["tests-cpython-cases.log"].splitlines()
        self.assertEqual(parts, [whole[0::2], whole[1::2]])
        self.assertIn(f"{halves[1]} programs identical", logs["tests-cpython-1"])
        self.assertEqual((report["sources"]["corpus_cases"], report["sources"]["syntax_cases"]), (cases, 2))
        # (the corpus's other cases: its three deviations and three rejections)
        self.assertEqual((report["sources"]["test_programs"], report["sources"]["rejection_tests"]), (cases - 6, 3))
        self.assertEqual((step["reference"], step["modes"], step["sample_index"], step["sample_count"]),
                         ("stage2", ["jit", "aot"], 0, 64))
        strata = {kind: f"tests/programs/s/{kind}.py" for kind, _, _ in STRATA}
        sample = ["tests/programs/a/plain.py", *sorted(strata.values())]
        self.assertEqual(step["sample_strata"], strata)
        self.assertEqual((step["sample"], step["sample_cases"]), (sample, len(sample)))
        # (the final gate draws the same sample from the checkout)
        self.assertEqual(merge_verification.hosted_sample(step["sample_strata"], self.root), sample)
        self.assertEqual((step["passed"], step["failed"], step["expected"]), (2 * len(sample), 0, 2 * len(sample)))
        self.assertIn(f"{halves[0]} programs identical", logs["tests-cpython"])
        self.assertIn("== check of the 2 syntax_*.py cases: stage 2, then CPython-hosted (tools/irsame.sh --check)\n"
                      "2 programs identical", logs["tests-cpython"])
        for kind, case in strata.items():
            self.assertIn(f"  {kind} {case}\n", logs["tests-cpython"])
        self.assertEqual(self.selected(logs["tests-cpython"]), sample)
        for failure in ("hosted-ir-differs", "hosted-check-differs", "suite-failure", "short-suite"):
            with self.subTest(failure=failure):
                results, reports, logs, files = self.run_hosted(failure)
                steps = [reports[group]["steps"][1] for group in ("hosted", "hosted-1")]
                # (only the half that compares the differing case fails, and its job; the sample and
                # the syntax checks are tests-cpython's)
                half = 1 if failure == "hosted-ir-differs" and "tests/programs/x/example.py" in whole[1::2] else 0
                self.assertNotEqual(results[half].returncode, 0)
                self.assertEqual(results[1 - half].returncode, 0, results[1 - half].stdout + results[1 - half].stderr)
                self.assertEqual(steps[half]["result"], "fail")
                self.assertEqual(steps[1 - half]["result"], "pass")
                if failure == "hosted-ir-differs":
                    self.assertFalse(steps[half]["ir_identical"])
                    self.assertIn("DIFF tests/programs/x/example.py", logs[steps[half]["name"]])
                if failure == "hosted-check-differs":
                    self.assertFalse(steps[0]["check_identical"])
                    check = logs["tests-cpython"].split("(tools/irsame.sh --check)\n", 1)[1]
                    self.assertTrue(check.startswith("DIFF tests/programs/x/syntax_example.py\n"), check)

    def test_hosted_fails_without_a_program_of_each_kind(self):
        for kind, _, _ in STRATA:
            with self.subTest(kind=kind):
                shutil.rmtree(self.root / "tests/programs/s", ignore_errors=True)
                self.add_strata(kind)
                result, report, logs = self.run_group("hosted")
                self.assertNotEqual(result.returncode, 0)
                step = report["steps"][1]
                self.assertEqual(step["result"], "fail")
                self.assertIsNone(step["sample_strata"][kind])
                self.assertIn(f"  {kind} none\n", logs["tests-cpython"])
                # (the other kinds still run, and pass: only the missing kind fails the step)
                self.assertEqual((step["passed"], step["failed"]), (step["expected"], 0))

    def test_ubsan_shards_need_an_instrumented_runtime(self):
        for group in (f"ubsan-{index}" for index in range(SHARD_COUNTS["ubsan"])):
            with self.subTest(group=group):
                result, report, logs = self.run_group(group, "plain-runtime")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(report["steps"][-1]["result"], "fail")
                self.assertNotIn("selected: ", logs[group])  # (no suite runs on an uninstrumented runtime)


if __name__ == "__main__":
    unittest.main()
