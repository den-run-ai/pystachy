"""Check collection tracing without substituting the code that records or prints it.

The C probe compiles collect(), gc_init() and their reporting functions from runtime.c.
Only the clock and the collector's work are replaced: a sweep resets the pacing counter
and changes the heap, so a trace taken too late cannot pass. The clock also makes logging
inside the timed interval fail. Native JIT/AOT controls exercise actual collection and exit.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
LLVM = os.environ.get("PYSTACHY_LLVM", "")
CC = shutil.which(str(Path(LLVM) / "clang") if LLVM else "clang")
if not LLVM and not CC:
    CC = shutil.which("cc")
HAVE_LLVM = all(shutil.which(str(Path(LLVM) / name) if LLVM else name)
                for name in ("clang", "opt", "lli", "llvm-link", "llvm-as"))
PREFIX = r"""
#define _GNU_SOURCE
#include <limits.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
typedef int64_t I;
typedef uintptr_t W;
#define STACK_PAST 16
#define MQ 4
static char *gc_bottom;
static I **gc_roots, gc_nroots;
static void ***pmap;
static uintptr_t mstk[2], mq[2 * MQ];
static I msp, nfiles, ntrk;
static char text_hints[8];
static int clock_calls, timing;
static _Noreturn void bad(const char *why) { fputs(why, stderr); exit(1); }
static _Noreturn void oom(void) { bad("out of memory\n"); }
"""
WORK = r"""
static int probe_clock_gettime(clockid_t clock, struct timespec *t) {
  if (clock != CLOCK_MONOTONIC) bad("wrong clock\n");
  /* A 2 ms interval crossing a second, including its nanosecond borrow. */
  t->tv_sec = clock_calls / 2 * 3 + 7 + clock_calls % 2;
  t->tv_nsec = clock_calls % 2 ? 1000000 : 999000000;
  clock_calls++; timing = !timing;
  return 0;
}
static int probe_fprintf(FILE *stream, const char *format, ...) {
  if (gc_busy || timing) bad("tracing inside collection or its timer\n");
  if (stream != stderr) bad("tracing changed stdout\n");
  va_list args; va_start(args, format);
  int n = vfprintf(stream, format, args);
  va_end(args);
  return n;
}
static void mark_roots(void) { if (!gc_busy) bad("collection is not busy\n"); }
static void scan(const W *p, const W *e) { (void)p; (void)e; }
static void weakrefs_sweep(void) { }
static void files_sweep(void) { }
static void trk_sweep(void) { }
static I trk_report(I *ex) { *ex = 0; return -1; }
static void sweep(void) {
  gc_allocd = 0; gc_heap -= 4096; gc_live = (gc_n + 1) * 1024;
  gc_limit = gc_live > gc_min ? gc_live : gc_min;
  gc_big = 0; gc_big_limit = gc_live > BIG_MIN ? gc_live : BIG_MIN;
}
#define clock_gettime probe_clock_gettime
#define fprintf probe_fprintf
#define __builtin_unwind_init() ((void)0)
"""
SUFFIX = r"""
int main(int argc, char **argv) {
  char stack[STACK_PAST];
  (void)gc_tick;                      /* direct collections do not use the allocation stress tick */
  if (argc == 2 && !strcmp(argv[1], "modes")) {
    const char *modes[] = {"trace", "stats", "off", "unknown", NULL};
    for (unsigned i = 0; i < sizeof modes / sizeof *modes; i++) {
      if (modes[i]) setenv("PYSTACHY_GC", modes[i], 1); else unsetenv("PYSTACHY_GC");
      gc_init(stack, NULL, 0);
      printf("%d %d %d\n", gc_off, gc_stats, gc_trace);
      free(pmap);
    }
    return 0;
  }
  gc_init(stack, NULL, 0);
  for (int n = 0; n < 2; n++) {
    gc_allocd = (n + 1) * 12345; gc_heap = (n + 2) * 8192; gc_peak = gc_heap;
    if (!gc_off) collect();
  }
  if (gc_stats) gc_report();
  printf("cycles=%lld clocks=%d time_ns=%lld\n", (long long)gc_n, clock_calls, (long long)gc_ns);
  free(pmap);
  return 0;
}
"""
PROGRAM = """import gc

kept = ["a" * 5000, "b" * 5000]
gc.collect()
print(len(kept), len(kept[0]), kept[1][-1])
gc.collect()
"""


def environment(directory, mode=None):
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYSTACHY_")}
    env.update(PYSTACHY_CACHE=str(Path(directory) / "cache"), PYSTACHY_PROGRAM_CACHE="0")
    if LLVM:
        env["PYSTACHY_LLVM"] = LLVM
    if mode is not None:
        env["PYSTACHY_GC"] = mode
    return env


def function(source, name):
    match = re.search(r"^(?:__attribute__\(\([a-z_, ]*\)\) )?static [A-Za-z_ ]+ " + name
                      + r"\([^\n]*\) \{.*?^\}", source, re.M | re.S)
    if match is None:
        raise AssertionError(f"missing runtime function: {name}")
    return match[0] + "\n"


def probe_source(runtime):
    state = []
    for pattern in (r"^#ifdef WASI_GC_SAFEPOINTS\n[\s\S]*?^#endif", r"^#define BIG_MIN\b[^\n]*",
                    r"^static I gc_min =[^\n]*", r"^static I gc_allocd,[^\n]*",
                    r"^static I gc_big,[^\n]*", r"^static int gc_off,[^\n]*"):
        match = re.search(pattern, runtime, re.M)
        if match is None:
            raise AssertionError(f"missing runtime declaration: {pattern}")
        state.append(match[0] + "\n")
    functions = ("gc_trace_report", "collect", "gc_report", "decnum", "gc_init")
    return PREFIX + "".join(state) + WORK + "".join(function(runtime, name) for name in functions) + SUFFIX


def records(stderr):
    return [dict((key, int(value)) for key, value in re.findall(r"(\w+)=(\d+)", line))
            for line in stderr.splitlines() if line.startswith("gc: cycle=")]


@unittest.skipUnless(CC, "a C compiler is required for collection trace controls")
class RuntimeGcTrace(unittest.TestCase):
    def compile(self, directory, source=None, flags=()):
        runtime = (ROOT / "runtime.c").read_text() if source is None else source
        path = Path(directory) / "probe"
        result = subprocess.run([CC, "-O2", "-Wall", "-Wextra", "-Werror", *flags, "-x", "c", "-", "-o", str(path)],
                                input=probe_source(runtime), capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return path

    def run_probe(self, path, mode=None, **settings):
        result = subprocess.run([str(path)], env={**environment(path.parent, mode), **settings},
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def check_trace(self, result, floor=32 << 20):
        self.assertEqual(result.stdout, "cycles=2 clocks=4 time_ns=4000000\n")
        expected = [{"cycle": i + 1, "pause_ns": 2000000, "charged_bytes": (i + 1) * 12345,
                     "live_bytes": (i + 1) * 1024, "heap_before_bytes": (i + 2) * 8192,
                     "heap_after_bytes": (i + 2) * 8192 - 4096, "min_bytes": floor,
                     "next_limit_bytes": floor, "large_limit_bytes": 4 << 20} for i in range(2)]
        self.assertEqual(records(result.stderr), expected)
        self.assertEqual(len(result.stderr.splitlines()), 3)
        self.assertEqual(result.stderr.splitlines()[-1],
                         "gc: 2 collections, 4.0 ms; heap peak 0.0 MiB; live 0.0 MiB at the last")

    def test_trace_keeps_pre_sweep_counts_and_reports_effective_floor(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.compile(directory)
            self.check_trace(self.run_probe(path, "trace"))
            self.check_trace(self.run_probe(path, "trace", PYSTACHY_GC_MIN="1"), 1 << 20)
            self.check_trace(self.run_probe(path, "trace", PYSTACHY_GC_MIN="invalid"))
            path = self.compile(directory, flags=("-DWASI_GC_SAFEPOINTS=1",))
            self.check_trace(self.run_probe(path, "trace"), 16 << 20)

    def test_plain_off_unknown_and_stats_keep_their_output_and_clock_cost(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.compile(directory)
            for mode in (None, "off", "unknown", "stats"):
                with self.subTest(mode=mode):
                    result = self.run_probe(path, mode)
                    self.assertEqual(records(result.stderr), [])
                    if mode == "stats":
                        self.assertEqual(result.stdout, "cycles=2 clocks=4 time_ns=4000000\n")
                        self.assertEqual(result.stderr,
                                         "gc: 2 collections, 4.0 ms; heap peak 0.0 MiB; live 0.0 MiB at the last\n")
                    else:
                        self.assertEqual(result.stdout, f"cycles={0 if mode == 'off' else 2} clocks=0 time_ns=0\n")
                        self.assertEqual(result.stderr, "")

    def test_initialization_selects_each_mode_without_stale_trace_flags(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.compile(directory)
            result = subprocess.run([str(path), "modes"], env=environment(directory),
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (0, "0 1 1\n0 1 0\n1 0 0\n0 0 0\n0 0 0\n", ""))

    def test_missing_pre_sweep_snapshot_is_detected(self):
        runtime = (ROOT / "runtime.c").read_text()
        old = "charged = gc_allocd; heap_before = gc_heap;"
        self.assertEqual(runtime.count(old), 1)
        with tempfile.TemporaryDirectory() as directory:
            path = self.compile(directory, runtime.replace(old, "charged = 0; heap_before = gc_heap;", 1))
            with self.assertRaises(AssertionError):
                self.check_trace(self.run_probe(path, "trace"))

    def test_logging_inside_the_measured_collection_is_detected(self):
        runtime = (ROOT / "runtime.c").read_text()
        old = "    clock_gettime(CLOCK_MONOTONIC, &t1);"
        self.assertEqual(runtime.count(old), 1)
        # The end timestamp must precede formatting, even when every collection is traced.
        moved = "    if (gc_trace) gc_trace_report(0, charged, heap_before);\n" + old
        with tempfile.TemporaryDirectory() as directory:
            path = self.compile(directory, runtime.replace(old, moved, 1))
            result = subprocess.run([str(path)], env=environment(directory, "trace"),
                                    capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("tracing inside collection or its timer", result.stderr)


@unittest.skipUnless(HAVE_LLVM, "native tracing requires clang, opt, lli, llvm-link and llvm-as")
class NativeGcTrace(unittest.TestCase):
    def test_jit_and_aot_preserve_stdout_and_finish_with_the_stats_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, executable = root / "program.py", root / "program"
            source.write_text(PROGRAM)
            driver = [sys.executable, str(ROOT / "pystachy.py")]
            build = subprocess.run([*driver, "build", str(source), "-o", str(executable)], cwd=ROOT,
                                   env=environment(directory), capture_output=True, text=True, timeout=180)
            self.assertEqual(build.returncode, 0, build.stderr)
            for command in ([str(executable)], [*driver, "run", str(source)]):
                for mode, stress in ((None, None), ("stats", None), ("trace", None), ("off", "1"), ("trace", "1")):
                    with self.subTest(command=command, mode=mode, stress=stress):
                        env = environment(directory, mode)
                        if stress:
                            env["PYSTACHY_GC_STRESS"] = stress
                        result = subprocess.run(command, cwd=ROOT, env=env,
                                                capture_output=True, text=True, timeout=120)
                        self.assertEqual((result.returncode, result.stdout), (0, "2 5000 b\n"), result.stderr)
                        trace = records(result.stderr)
                        count = len(trace) if mode == "trace" else 2
                        if mode == "trace":
                            if stress:
                                self.assertGreater(count, 2)
                            else:
                                self.assertEqual(count, 2)
                            self.assertEqual([row["cycle"] for row in trace], list(range(1, count + 1)))
                            self.assertTrue(any(row["live_bytes"] > 0 for row in trace))
                            for row in trace:
                                self.assertGreaterEqual(row["pause_ns"], 0)
                                self.assertGreaterEqual(row["live_bytes"], 0)   # stress can collect before the first allocation
                                self.assertEqual(row["min_bytes"], 32 << 20)
                                self.assertEqual(row["next_limit_bytes"], max(row["live_bytes"], row["min_bytes"]))
                        else:
                            self.assertEqual(trace, [])
                        if mode in ("trace", "stats"):
                            self.assertRegex(result.stderr.splitlines()[-1],
                                             rf"^gc: {count} collections, \d+\.\d ms; heap peak \d+\.\d MiB; live \d+\.\d MiB at the last$")
                        else:
                            self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
