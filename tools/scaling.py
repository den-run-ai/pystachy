"""How compile time grows with the size of the program: generated programs, timed IR generation.

usage: python3 tools/scaling.py [-c LABEL=COMMAND]... [-s SHAPE,...] [-x SHAPE,...] [-n N,...] [-r RUNS] [--ops] [--check]
                                [--keep DIR] [-j JOBS]
       (defaults: the checkout's -c "hosted=python3 pystachy.py" -c "native=./pystachy", every shape,
       -n 1000,2000,4000, -r 3, -j 1)
Each shape is a family of programs whose size grows with N:
  funcs    N small annotated functions and 10 global variables
  globals  N global variables and 10 functions
  both     N functions and N global variables (function i reads global i)
  long     one function of N if statements, each assigning a new local variable
  top      N if statements in module code, each assigning a new global variable
  classes  N classes, each with an __init__ that sets two fields and a method
  modules  N imported modules, each with three functions and three globals
  fields   one class whose __init__ sets N fields and a method that reads them all
  calls    an imported module of N functions, each calling the one before it
  imports  N modules, each importing the one before it (the program imports them in order)
  stdlib   N imported modules, each importing math, os and sys and four functions of math
  breaks   one while True loop of N breaks, each after an assignment to a new variable
  exits    one while True loop of N ifs, each breaking after an assignment to a new variable,
           with another new variable assigned before each if
  elifs    one function of an elif chain of N / 10 branches, whose else block assigns N new
           variables (N / 10: the CPython-hosted compiler's recursion stops at about 490)
  topelifs an elif chain of N / 10 branches in module code, before any call into user code
  strelifs an elif chain of N / 4 branches in module code, each assigning its own string to a
           variable that the else block sets to None (the IR check's union proof visits a join
           again where a branch changes its facts: a string's own fact changed each)
  comps    one function of N variables and N list comprehensions
  chain    one function that computes a dict key through N statements of 50 xors each, then
           tests and updates it (Gen.canon follows the key's chain of values)
  lookups  one function of N reads of a dict, each of another key (dictfuse's lookups that hold)
  gdicts   N global dicts and one function that sets each (Gen.reaching walks back from each load)
  dropped  one function whose if sys.platform == "win32" block, dropped at compile time, binds N
           variables, each read further on where a test that is false guards it
  nones    N globals assigned None, then an int, then each tested in an if: Gen.none_type types
           each from the values the module's statements assign it
  nulls    one function of N if statements, each reading a field of the parameter its first
           statement read (nullcheck's walk down the dominator tree drops their checks)
  handlers one function of N try/except statements, each binding a distinct handler target
  samehandlers the same statements reusing one handler target (a control for binding scans)
  rows     N statements in module code that append a dict to one list, and N that set an item of
           one dict to a list: one block of 2N calls that may write memory (the IR check's union
           proof forgets what memory held at each, and names the values equal to a forgotten one)
  looplocals one function whose loop assigns an item that may be None to N locals, and tests and
           reads each (the IR check's bounded check of optional reads has a bit for each local)
  loopunions the same loop over items that are an int or a str, each local tested with isinstance
           and read in both branches (the union proof keeps a local's facts only where a load
           may still read it, and the values each block still reads are found by the words of
           bits that hold one)
  pyintcalls one function of a python-int module whose result is a call of an imported module's
           function of 64-bit int parameters, nested N / 25 deep, each the first argument of the
           one around it (deciding whether each argument is a promoting int dried the calls inside
           it again for each call around them: time exponential in the depth, #2236)
  nested   one function of defs nested in one another, each calling the one inside it and the
           innermost reading the outermost's parameter, sqrt(2N / 5) deep (14 and 20 for N = 500
           and 1000): N is the size of the program, whose text grows with the square of its
           depth, as the work of the passes that walk each function with those inside it does
           (Gen.scan_imports scanned each def's body twice, so the innermost's 2 ** (depth + 1)
           times; CPython's parser refuses the 100 levels of indentation of depth 99, N = 24503)
  agens    one coroutine of async for loops nested in one another, each over a call of an async
           generator, sqrt(N / 12) deep (6, 9, 12 and 18 for N = 500 to 4000; CPython refuses more
           than 20 statically nested blocks): each loop's body holds the loops inside it, which the
           passes over a loop must not walk again for each loop around them
Each cell is the median of RUNS runs of "COMMAND ir main.py -o /dev/null" in seconds, startup
included; "x" is its growth from the previous N (2.0 is linear when N doubles, 4.0 quadratic).
--ops adds, for each COMMAND that runs a .py file (the CPython-hosted compiler), the number of
the compiler's source lines executed in all ("lines") and inside Gen.flow_program, the
definite-assignment pass ("flow"), and the items its calls of dict(), list(), tuple(), sorted()
and the copy() methods copy and those of list.index(), count(), insert() and remove() scan
("items", work a line count misses): counts that do not depend on the machine (sys.monitoring
counts them, so --ops needs Python 3.12 or later).
A compiler that fails shows "failed", and its last line of stderr follows the table.
--check makes the exit status 1 if a compiler fails, or if a count of --ops grows more than 1.1
times as fast as N (a superlinear pass): tests/verify.sh runs it on N = 500 and 1000.
--keep DIR writes the generated programs to DIR/SHAPE-N/ instead of a temporary directory.
-x leaves the shapes it names out of those -s gives (default: all), so that tests/verify.sh's
scaling-1 checks every shape its scaling-0 does not, a new one too.
-j measures JOBS shapes at a time (0: one per CPU) and prints the table in the same order. The
counts --check compares do not depend on the machine or its load; the seconds do, so measure
timings with -j 1 (tests/verify.sh's checks use -j: there the seconds are informational only).
"""
import concurrent.futures
import glob
import importlib.util
import json
import math
import os
import shlex
import statistics
import subprocess
import sys
import tempfile
import time


def funcs(n):
    src = [f"g{j} = {j}" for j in range(10)]
    for i in range(n):
        src += [f"def f{i}(x: int) -> int:", f"    if x > g{i % 10}:", f"        return x + {i}", "    return x - 1"]
    src.append(f"print(f0(1) + f{n - 1}(20))")
    return {"main.py": src}


def globals_(n):
    src = [f"g{j} = {j}" for j in range(n)]
    for i in range(10):
        src += [f"def f{i}(x: int) -> int:", f"    if x > g{i * n // 10}:", f"        return x + {i}", "    return x - 1"]
    src.append(f"print(f0(1) + f9(20) + g{n - 1})")
    return {"main.py": src}


def both(n):
    src = [f"g{j} = {j}" for j in range(n)]
    for i in range(n):
        src += [f"def f{i}(x: int) -> int:", f"    if x > g{i}:", f"        return x + {i}", "    return x - 1"]
    src.append(f"print(f0(1) + f{n - 1}(20))")
    return {"main.py": src}


def long(n):
    src = ["def big(x: int) -> int:", "    v0 = x"]
    for i in range(1, n):
        src += [f"    if v{i - 1} > {i % 7}:", f"        v{i} = v{i - 1} - 1", "    else:", f"        v{i} = v{i - 1} + 2"]
    src += [f"    return v{n - 1}", "print(big(5))"]
    return {"main.py": src}


def top(n):
    src = ["v0 = 5"]
    for i in range(1, n):
        src += [f"if v{i - 1} > {i % 7}:", f"    v{i} = v{i - 1} - 1", "else:", f"    v{i} = v{i - 1} + 2"]
    src.append(f"print(v{n - 1})")
    return {"main.py": src}


def classes(n):
    src = []
    for i in range(n):
        src += [f"class C{i}:", "    def __init__(self, a: int):", "        self.a = a", f"        self.b = a + {i}",
                "    def get(self) -> int:", "        return self.a + self.b"]
    src.append(f"print(C0(1).get() + C{n - 1}(2).get())")
    return {"main.py": src}


def modules(n):
    out = {"main.py": [f"import m{i}" for i in range(n)] + [f"print(m0.f0(1) + m{n - 1}.f2(2))"]}
    for i in range(n):
        src = [f"k{j} = {i + j}" for j in range(3)]
        for j in range(3):
            src += [f"def f{j}(x: int) -> int:", f"    if x > k{j}:", f"        return x + {j}", "    return x - k0"]
        out[f"m{i}.py"] = src
    return out


def fields(n):
    src = ["class K:", "    def __init__(self, a: int):"] + [f"        self.f{i} = a + {i}" for i in range(n)]
    src += ["    def total(self) -> int:", "        t = 0"] + [f"        t += self.f{i}" for i in range(n)]
    src += ["        return t", "print(K(1).total())"]
    return {"main.py": src}


def calls(n):
    src = ["def f0(x: int) -> int:", "    return x"]
    for i in range(1, n):
        src += [f"def f{i}(x: int) -> int:", f"    return f{i - 1}(x) + 1"]
    return {"main.py": ["import lib", f"print(lib.f{n - 1}(1))"], "lib.py": src}


def imports(n):
    out = {"main.py": [f"import m{i}" for i in range(n)] + [f"print(m{n - 1}.f(1))"]}
    for i in range(n):
        out[f"m{i}.py"] = ([f"import m{i - 1}"] if i > 0 else []) + [f"k = {i}", "def f(x: int) -> int:", "    return x + k"]
    return out


def stdlib(n):
    out = {"main.py": [f"import m{i}" for i in range(n)] + [f"print(m0.f(1.0) + m{n - 1}.f(2.0))"]}
    for i in range(n):
        out[f"m{i}.py"] = ["import math", "import os", "import sys", "from math import ceil, fabs, floor, sqrt",
                           "def f(x: float) -> float:", f"    return sqrt(x) + {i}"]
    return out


def breaks(n):
    src = ["def big(x: int) -> int:", "    v0 = x", "    while True:"]
    for i in range(1, n):
        src += [f"        v{i} = v{i - 1} + 1", f"        if v{i} > {i % 7}:", "            break"]
    src += ["        break", "    return v0", "print(big(5))"]
    return {"main.py": src}


def exits(n):
    src = ["def big(x: int) -> int:", "    while True:"]
    for i in range(n):
        src += [f"        w{i} = x", f"        if x == {i}:", f"            v{i} = w{i}", "            break"]
    src += ["        x += 1", "    return x", f"print(big({n // 2}))"]
    return {"main.py": src}


def elifs(n):
    src = ["def big(c: int) -> int:", "    if c == 0:", "        r = 0"]
    for i in range(1, n // 10):
        src += [f"    elif c == {i}:", f"        r = {i}"]
    src += ["    else:", "        r = -1"] + [f"        t{j} = c + {j}" for j in range(n)]
    src += ["    return r", "print(big(3), big(-5))"]
    return {"main.py": src}


def topelifs(n):
    src = ["import sys", "c = len(sys.argv)", "if c == 0:", "    r = 0"]
    for i in range(1, n // 10):
        src += [f"elif c == {i}:", f"    r = {i}"]
    src += ["else:", "    r = -1", "print(r)"]
    return {"main.py": src}


def strelifs(n):
    src = ["import sys", "c = len(sys.argv)", "if c == 0:", '    r = "s0"']
    for i in range(1, n // 4):
        src += [f"elif c == {i}:", f'    r = "s{i}"']
    src += ["else:", "    r = None", "print(r)"]
    return {"main.py": src}


def comps(n):
    src = ["def big(c: int) -> int:", "    t = 0"] + [f"    v{i} = c + {i}" for i in range(n)]
    src += [f"    t += len([x + v{i} for x in range({i % 3})])" for i in range(n)]
    src += ["    return t", "print(big(1))"]
    return {"main.py": src}


def chain(n):
    src = ["def big(x: int) -> int:", "    d: dict[int, int] = {0: 1, 51: 2}", "    k = x"]
    src += ["    k = k ^ " + " ^ ".join(str(j) for j in range(1, 51))] * n
    src += ["    if k in d:", "        d[k] += 10", "    return d[0] + d[51]", "print(big(0))"]
    return {"main.py": src}



def lookups(n):
    src = ["def big(d: dict[str, int]) -> int:", "    t = 0"] + [f"    t += d['k{i}']" for i in range(n)]
    src += ["    return t", "d: dict[str, int] = {}", f"for i in range({n}):", "    d['k' + str(i)] = i", "print(big(d))"]
    return {"main.py": src}



def gdicts(n):
    src = [f"D{i}: dict[str, int] = {{}}" for i in range(n)]
    src += ["def big() -> int:"] + [f"    D{i}['a'] = {i}" for i in range(n)]
    src += [f"    return D0['a'] + D{n - 1}['a']", "print(big())"]
    return {"main.py": src}


def dropped(n):
    src = ["import sys", "def big(x: int) -> int:", "    t = x", "    if sys.platform == 'win32':"] + [f"        w{i} = {i}" for i in range(n)]
    src += [f"    t += w{i} if x < 0 else {i}" for i in range(n)]
    src += ["    return t", "print(big(5))"]
    return {"main.py": src}


def nones(n):
    src = [f"v{i} = None" for i in range(n)] + [f"v{i} = {i}" for i in range(n)] + ["total = 0"]
    for i in range(n):
        src += [f"if v{i} is not None and v{i} >= 0:", f"    total += v{i} * 2"]
    src.append("print(total)")
    return {"main.py": src}


def nulls(n):
    src = ["class Box:", "    def __init__(self, v: int) -> None:", "        self.v = v",
           "def big(b: Box | None, c: int) -> int:", "    t = b.v"]
    for i in range(n):
        src += [f"    if c > {i}:", f"        t += b.v * {i % 5}"]
    src += ["    return t", "print(big(Box(2), 3))"]
    return {"main.py": src}


def handlers(n, same=False):
    src = ["def big() -> int:"]
    for i in range(n):
        src += ["    try:", "        pass", f"    except ValueError as e{0 if same else i}:", "        pass"]
    src += ["    return 1", "print(big())"]
    return {"main.py": src}


def samehandlers(n):
    return handlers(n, True)


def rows(n):
    src = ["people = []", "d = {}"]
    for i in range(n):
        src += [f'people.append({{"name": "user{i}", "age": {20 + i % 50}}})', f'd["k{i}"] = [{i}, "s{i}"]']
    src.append('print(len(people), len(d), sum(p["age"] for p in people))')
    return {"main.py": src}


def looplocals(n):
    src = ["def big(ps: list[str | None]) -> int:", "    t = 0", "    for x in ps:"]
    for i in range(n):
        src += [f"        y{i} = x", f"        if y{i} is not None:", f"            t += len(y{i})"]
    src += ["    return t", 'print(big(["a", None]))']
    return {"main.py": src}


def loopunions(n):
    src = ["def big(ps: list[int | str]) -> int:", "    t = 0", "    for x in ps:"]
    for i in range(n):
        src += [f"        y{i} = x", f"        if isinstance(y{i}, str):", f"            t += len(y{i})", "        else:", f"            t += y{i}"]
    src += ["    return t", 'print(big(["a", 2]))']
    return {"main.py": src}


def pyintcalls(n):
    e = "n"
    for _ in range(n // 25):
        e = f"h({e}, g())"
    main = ["# pystachy: python-int", "from m import h", "def g() -> int:", "    return 1", "def run(n: int) -> int:", f"    return {e}", "print(run(5))"]
    return {"main.py": main, "m.py": ["def h(a: int, b: int) -> int:", "    return a + b"]}


def nested(n):
    depth = math.isqrt(2 * n // 5)
    src = ["def outer(x):"] + ["    " * (i + 1) + f"def f{i}(y):" for i in range(depth)]
    src.append("    " * (depth + 1) + "return x + y")
    src += ["    " * (i + 1) + f"return f{i}(y) + 1" for i in range(depth - 1, 0, -1)]
    src += ["    return f0(x)", "print(outer(3))"]
    return {"main.py": src}


def agens(n):
    depth = math.isqrt(n // 12)
    src = ["async def items(k: int):", "    yield k", "    yield k + 1", "", "", "async def main() -> int:", "    t = 0"]
    src += ["    " * (i + 1) + f"async for x{i} in items({i}):" for i in range(depth)]
    src.append("    " * (depth + 1) + "t += " + " + ".join(f"x{i}" for i in range(depth)))
    src += ["    return t", "", "", "co = main()", "try:", "    co.send(None)", "except StopIteration as e:", "    print(e.value)"]
    return {"main.py": src}


SHAPES = {"funcs": funcs, "globals": globals_, "both": both, "long": long, "top": top, "classes": classes, "modules": modules,
          "fields": fields, "calls": calls, "imports": imports, "stdlib": stdlib, "breaks": breaks, "exits": exits, "elifs": elifs,
          "topelifs": topelifs, "strelifs": strelifs, "comps": comps, "chain": chain,
          "lookups": lookups, "gdicts": gdicts, "dropped": dropped, "nones": nones, "nulls": nulls,
          "handlers": handlers, "samehandlers": samehandlers, "rows": rows, "looplocals": looplocals, "loopunions": loopunions,
          "pyintcalls": pyintcalls, "nested": nested, "agens": agens}


def write(d, files):
    os.makedirs(d, exist_ok=True)
    for name, src in files.items():
        with open(os.path.join(d, name), "w") as f:
            f.write("\n".join(src) + "\n")
    return os.path.join(d, "main.py")


def failed(p):
    lines = p.stderr.strip().splitlines()
    return lines[-1] if lines else f"exit status {p.returncode}"


def timed(cmd, prog, runs):
    # the median time in seconds, or why the compiler failed
    ts = []
    for _ in range(runs):
        t = time.perf_counter()
        p = subprocess.run(cmd + ["ir", prog, "-o", os.devnull], capture_output=True, text=True)
        ts.append(time.perf_counter() - t)
        if p.returncode != 0:
            return failed(p)
    return statistics.median(ts)


def ops(cmd, prog):
    # the hosted compiler run under count(): its counts come back in a temporary file
    script = next(a for a in cmd if a.endswith(".py"))
    with tempfile.NamedTemporaryFile(suffix=".json") as f:
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "--count", f.name, script, "ir", prog, "-o", os.devnull],
                           capture_output=True, text=True)
        if p.returncode != 0:
            return failed(p)
        return json.load(open(f.name))


def count(out, script, args):
    # run the compiler script with args, counting its executed lines (all, and inside flow_program)
    # and the items its calls of copying or scanning builtins go through
    # The launcher's code no longer contains Gen. Load it without running main,
    # then monitor the facade method and every compiler component it calls.
    root = os.path.dirname(os.path.abspath(script))
    sys.path.insert(0, root)
    spec = importlib.util.spec_from_file_location("pystachy_scaling", script)
    compiler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compiler)
    flow = [compiler.Gen.flow_program.__code__]
    compiler_files = {os.path.abspath(script)} | {
        os.path.abspath(p) for p in glob.glob(os.path.join(root, "src", "**", "*.py"), recursive=True)}
    mon = sys.monitoring
    tool = mon.PROFILER_ID
    mon.use_tool_id(tool, "scaling")
    n = {"lines": 0, "flow": 0, "items": 0}
    depth = [0]
    work = {id(f) for f in [dict, list, tuple, sorted, dict.copy, list.copy, list.index, list.count, list.insert, list.remove]}

    # whether a code object is the compiler's, by its file, found once per file: os.path.abspath at
    # each of the hundreds of millions of events cost more than counting them
    mine = {}

    def line(c, _):
        inside = mine.get(c.co_filename)
        if inside is None:
            inside = mine[c.co_filename] = os.path.abspath(c.co_filename) in compiler_files
        if not inside:
            return mon.DISABLE
        n["lines"] += 1
        if depth[0] > 0:
            n["flow"] += 1

    def call(c, _, f, arg0):
        # (a method's arg0 is the object it is called on)
        inside = mine.get(c.co_filename)
        if inside is None:
            inside = mine[c.co_filename] = os.path.abspath(c.co_filename) in compiler_files
        if not inside:
            return mon.DISABLE
        if id(f) in work and hasattr(arg0, "__len__"):
            n["items"] += len(arg0)

    def enter(*_):
        depth[0] += 1

    def leave(*_):
        depth[0] -= 1

    mon.register_callback(tool, mon.events.LINE, line)
    mon.register_callback(tool, mon.events.CALL, call)
    mon.register_callback(tool, mon.events.PY_START, enter)
    mon.register_callback(tool, mon.events.PY_RETURN, leave)
    for c in flow:
        mon.set_local_events(tool, c, mon.events.PY_START | mon.events.PY_RETURN)
    mon.set_events(tool, mon.events.LINE | mon.events.CALL)
    sys.argv = [script] + args
    try:
        compiler.main()
    finally:
        mon.set_events(tool, 0)
        with open(out, "w") as f:
            json.dump(n, f)


def measure(s, sizes, cols, runs, tmp):
    # the table's rows of shape s, the failures (by compiler and shape) and the counts that grew too fast
    rows, errors, fast = [], {}, []
    prev = {}
    prevn = 0
    for n in sizes:
        prog = write(os.path.join(tmp, f"{s}-{n}"), SHAPES[s](n))
        row = f"| {s} | {n} |"
        for k, (label, cmd, isops) in enumerate(cols):
            r = ops(cmd, prog) if isops else timed(cmd, prog, runs)
            if isinstance(r, str):
                errors[(label, s)] = f"{label} on {s} {n}: {r}"
                row += " failed | | | | | |" if isops else " failed | |"
                prev.pop(k, None)
                continue
            vals = [r["lines"], r["flow"], r["items"]] if isops else [r]
            for j, v in enumerate(vals):
                grow = f"{v / prev[k][j]:.1f}" if k in prev and prev[k][j] > 0 else ""
                row += f" {v} | {grow} |" if isops else f" {v:.3f} | {grow} |"
                if isops and grow and v / prev[k][j] > 1.1 * n / prevn:
                    fast.append(f"{label} on {s}: {['lines', 'flow', 'items'][j]} grew {grow} times from N = {prevn} to {n}")
            prev[k] = vals
        prevn = n
        rows.append(row)
    return rows, errors, fast


def main():
    argv = sys.argv[1:]
    if argv[:1] == ["--count"]:
        return count(argv[1], argv[2], argv[3:])
    comps, shapes, excluded, sizes, runs, want_ops, check, keep, jobs = [], list(SHAPES), [], [1000, 2000, 4000], 3, False, False, "", 1
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--ops":
            want_ops = True
            i += 1
            continue
        if a == "--check":
            check = True
            i += 1
            continue
        if i + 1 >= len(argv):
            sys.exit(__doc__)
        v = argv[i + 1]
        if a == "-c":
            label, _, cmd = v.partition("=")
            comps.append((label, shlex.split(cmd)))
        elif a == "-s":
            shapes = v.split(",")
        elif a == "-x":
            excluded = v.split(",")
        elif a == "-n":
            sizes = [int(x) for x in v.split(",")]
        elif a == "-r":
            runs = int(v)
        elif a == "--keep":
            keep = v
        elif a == "-j":
            jobs = int(v) or os.cpu_count() or 1
        else:
            sys.exit(__doc__)
        i += 2
    for s in shapes + excluded:
        if s not in SHAPES:
            sys.exit(f"unknown shape {s}: one of {', '.join(SHAPES)}")
    shapes = [s for s in shapes if s not in excluded]
    if not comps:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        comps = [("hosted", [sys.executable, os.path.join(root, "pystachy.py")]), ("native", [os.path.join(root, "pystachy")])]
    cols = []
    for label, cmd in comps:
        cols.append((label, cmd, False))
        if want_ops and any(a.endswith(".py") for a in cmd):
            cols.append((label, cmd, True))
    head = "| shape | N |"
    rule = "| --- | ---: |"
    for label, _, isops in cols:
        head += f" {label} lines | x | flow | x | items | x |" if isops else f" {label} s | x |"
        rule += " ---: | ---: | ---: | ---: | ---: | ---: |" if isops else " ---: | ---: |"
    print(head)
    print(rule, flush=True)
    errors = {}
    fast = []
    with tempfile.TemporaryDirectory() as tmp:
        # (each shape is measured on its own, its sizes in order, so shapes can run side by side)
        with concurrent.futures.ThreadPoolExecutor(max(1, jobs)) as ex:
            measured = [ex.submit(measure, s, sizes, cols, runs, keep or tmp) for s in shapes]
            for m in measured:
                rows, errs, fasts = m.result()
                for row in rows:
                    print(row, flush=True)
                errors.update(errs)
                fast += fasts
    for e in errors.values():
        print(e)
    for e in fast:
        print(e)
    if check and (errors or fast):
        sys.exit(1)


if __name__ == "__main__":
    main()
