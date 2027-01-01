"""Check that backing out compiler work gives back everything it did (#1804, #1857).

Hosted, outside the compiler subset. The compiler compiles work again in place, from where it
started, instead of compiling the whole program again: Gen.declined_at and joins_again back out a
function body (Gen.tried_back and the frame, building, making and specing), and program.py's
gen_admit_program takes back an admission. That is only right if the back-out takes back all the
work did. This tool compiles each program twice, each in a process of its own: as the compiler
does ("plain"), and backing out each such piece of work once it has completed and compiling it
again ("backout"). Both compiles must print the same IR, messages and exit status. Each process is
forked from a server that has imported the compiler and compiled nothing, so it starts as a new
process would once it had imported the compiler; --fresh starts new processes instead.

By default every outermost body that discover compiles is backed out (those that made a class
or a function are left, as gen_function and declined_at refuse them).

With --admit, every admission (program.py's gen_prep_admit) that completes is taken back to where
it started (gen_admission_back, as gen_admit_program does where admission asks for more hierarchies)
and runs again; with --state the generator's state is then also compared with a snapshot taken
where it started, apart from the fields in EXPECTED and FACTS and the hierarchies admission adds
to (ADMITTED).

With --decl, every discover that completes goes back to mark A once: the driver takes it as a
restart that needs no load (driver.compile_program), which learns nothing, and so compiles a round
from mark A, a new Gen that starts from what normalizing made (program.py's gen_normal_carry) on
the tree as it was there, and runs admission, declarations and discover again. The rounds the
compiler takes itself are checked with it. Every field of a Gen at mark A that is not a new Gen's
must be one that gen_normal_carry carries (CARRIED, read from its source). With --state, a third
compile takes each of those attempts as the compiler did before rounds, normalizing again, and the
state at every arrival at mark A (the Gen, the program's modules and the compiler's module tables)
must be the same in both: so no product of normalizing is missing from a round, and nothing after
the mark changed one. Prepare takes no mark where normalizing read a fact that a restart may change
(program.py's gen_prepare_program); --ungated takes it there all the same, a negative control.

With --all, each program is checked in every mode, as tests/verify.sh's backout-I groups check the
corpus: bodies, --admit --state and --decl --state, all against one plain compile. Each line that
differs names its mode, a count follows for each mode, and --report writes those counts as JSON.

usage: python3 -I tools/compiler_state_backout.py [--admit|--decl [--state]|--all [--report FILE]] [--jobs N] [--control|--ungated] [--fresh] PROGRAM...
  --control  negative control: nothing is taken back but the frame (bodies) or nothing at all
             (--admit), or a round starts without one of normalizing's products, the
             optimizations on (--decl), so programs whose work makes anything must differ
  --ungated  negative control (--decl): prepare takes mark A where normalizing read a fact, so a
             program whose restart changes that fact must differ from restarts (--state)
  --fresh    start each compile as a new process, not forked from the server
Prints a line per program that differs and a count; exits 1 if any differs.
"""
from __future__ import annotations

import argparse
import ast
import concurrent.futures
import hashlib
import json
import multiprocessing
import multiprocessing.forkserver
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parent.parent

# (written while discover runs and not part of what it computes: first-read locations kept for
# tools/inference_restarts.py, and flags discover_code sets again where it starts)
EXPECTED = {"hintwhere", "compiling", "modlevel"}
# (facts that a pass learns and keeps, as the program's next pass would have them: joins that a
# function body's compile found and compiled it again with (joins_again), attempts declined where
# they were made (redeclined) and narrowings wanted, there too (wanted_at))
FACTS = {"hints", "joinreplays", "newx", "xnot", "declined_here", "newwant", "xwant", "wanted_here"}
# (module-level caches: of pure functions, or display names by specialization, which the driver
# keeps across a program's passes too)
# (what admission adds to and keeps when it runs again in place: program.py's gen_admit_program)
ADMITTED = {"g.hierarchies", "g.admitted_named", "g.admitted_here"}
PURE = {"ir.SLOT_NAMES", "ir.SLOT_FLAGS", "ir.SLOT_STACK", "ir.ADDRESSES", "ir.POINTEES", "ir.ONENUMS", "ir.OPERANDS", "ir.TMPNAMES", "ir.LABELNAMES", "ir.PARAMS", "ir.PARAM_IDS",
        "specs.SPECSHOW", "templates.SPECSHOW", "utils.SPECSHOW", "syntax.SHARED"}


def carried():
    # the Gen fields that a round from mark A starts with: those program.py's gen_normal_carry assigns
    tree = ast.parse((ROOT / "src/pystachy_compiler/program.py").read_text())
    [fn] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "gen_normal_carry"]
    return [t.attr for st in fn.body if isinstance(st, ast.Assign) for t in st.targets
            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self"]


def freeze(value, seen, memo):
    # a value's contents, without object identities, so that records rebuilt equal compare equal.
    # Each container and compiler object is frozen once per state (memo, by identity: nothing
    # changes while a state is read), so that the syntax trees many roots share cost one walk; a
    # cycle is marked where it closes, and the object it returns to is frozen where it is first met
    if type(value) in (type(None), bool, int, str, bytes):
        return value
    if type(value) is float:
        return ("float", value.hex())
    ident = id(value)
    if ident in seen:
        return ("<cycle>",)
    if ident in memo:
        return memo[ident]
    seen.add(ident)
    try:
        if type(value) in (list, tuple):
            out = (type(value).__name__,) + tuple(freeze(v, seen, memo) for v in value)
        elif type(value) is dict:
            out = ("dict",) + tuple((freeze(k, seen, memo), freeze(v, seen, memo)) for k, v in value.items())
        elif type(value) in (set, frozenset):
            out = ("set",) + tuple(sorted(repr(v) for v in value))
        elif type(value).__module__.startswith("src.pystachy_compiler.") and hasattr(value, "__dict__"):
            out = ("obj", type(value).__name__) + tuple((k, freeze(v, seen, memo)) for k, v in vars(value).items())
        else:
            out = ("opaque", type(value).__name__)
    finally:
        seen.discard(ident)
    memo[ident] = out
    return out


def roots(g):
    # (not g.normal, mark A's record: the same object on both sides of a comparison, whose shared
    # fields are roots of their own and whose copies only mark A writes; freezing it would walk
    # the program's trees again, through its modules, for every state)
    out = {"g." + k: v for k, v in vars(g).items() if k not in EXPECTED and k not in FACTS and k != "normal"}
    # (a path's stamp of 0 is its absence: path_undo writes it back)
    out["g.pstamps"] = {k: v for k, v in g.pstamps.items() if v != 0}
    for name, mod in list(sys.modules.items()):
        if name.startswith("src.pystachy_compiler.") and mod is not None:
            for k, v in vars(mod).items():
                key = name.rsplit(".", 1)[1] + "." + k
                if type(v) in (list, dict, set) and not k.startswith("__") and key not in PURE:
                    out[key] = v
    return out


def snapshot(g):
    memo = {}
    return {k: freeze(v, set(), memo) for k, v in roots(g).items()}


def first_difference(a, b, path):
    # the first path at which two frozen values differ, for the report
    if a == b:
        return ""
    if type(a) is tuple and type(b) is tuple and len(a) > 0 and len(b) > 0 and a[0] == b[0] and a[0] in ("list", "tuple", "dict", "obj"):
        head = 2 if a[0] == "obj" else 1
        if a[0] == "obj" and a[1] != b[1]:
            return f"{path}: {a[1]} -> {b[1]}"
        if a[0] in ("dict", "obj"):
            # (pairs: a dict's keys and values, an object's attribute names and values)
            ka = [x[0] for x in a[head:]]
            kb = [x[0] for x in b[head:]]
            if ka != kb:
                gone = [k for k in ka if k not in kb]
                new = [k for k in kb if k not in ka]
                return f"{path}: {len(ka)} -> {len(kb)} items; removed {repr(gone)[:100]} added {repr(new)[:100]}"
            for x, y in zip(a[head:], b[head:]):
                name = x[0] if a[0] == "obj" else "[" + repr(x[0])[:60] + "]"
                d = first_difference(x[1], y[1], f"{path}.{name}" if a[0] == "obj" else f"{path}{name}")
                if d != "":
                    return d
            return ""
        if len(a) != len(b):
            return f"{path}: {len(a) - 1} -> {len(b) - 1} items"
        for i in range(1, len(a)):
            d = first_difference(a[i], b[i], f"{path}[{i - 1}]")
            if d != "":
                return d
        return ""
    return f"{path}: {repr(a)[:120]} -> {repr(b)[:120]}"


def digest(value, memo, active):
    # freeze(value)'s digest, without building it: each container and compiler object is read
    # once (memo, by identity: nothing changes while a state is read), so that the syntax trees
    # that many roots share cost one walk
    if type(value) in (type(None), bool, int, str, bytes):
        return repr(value)
    if type(value) is float:
        return "float " + value.hex()
    ident = id(value)
    if ident in active:
        return "<cycle>"
    if ident in memo:
        return memo[ident]
    active.add(ident)
    try:
        if type(value) in (list, tuple):
            parts = [type(value).__name__] + [digest(v, memo, active) for v in value]
        elif type(value) is dict:
            parts = ["dict"] + [digest(k, memo, active) + ":" + digest(v, memo, active) for k, v in value.items()]
        elif type(value) in (set, frozenset):
            parts = ["set"] + sorted(repr(v) for v in value)
        elif type(value).__module__.startswith("src.pystachy_compiler.") and hasattr(value, "__dict__"):
            parts = ["obj", type(value).__name__] + [k + "=" + digest(v, memo, active) for k, v in vars(value).items()]
        else:
            parts = ["opaque", type(value).__name__]
    finally:
        active.discard(ident)
    # (lengths keep the parts apart)
    out = hashlib.blake2b("".join(f"{len(x)} {x}" for x in parts).encode("utf-8", "surrogatepass"), digest_size=12).hexdigest()
    memo[ident] = out
    return out


def digests(g, mods):
    # the state at mark A, a digest for each root: the Gen's fields (but the mark it carries), the
    # program's modules and the compiler's module tables
    out = {}
    memo = {}
    found = {"g." + k: v for k, v in vars(g).items() if k != "normal"}
    found["mods"] = mods
    for name, mod in list(sys.modules.items()):
        if name.startswith("src.pystachy_compiler.") and mod is not None:
            for k, v in vars(mod).items():
                if type(v) in (list, dict, set) and not k.startswith("__"):
                    found[name.rsplit(".", 1)[1] + "." + k] = v
    for k, v in found.items():
        out[k] = digest(v, memo, set())
    return out


def child(how, path, state, control, admit=False, decl=False, ungated=False):
    # (in a process of its own, which has compiled nothing: the compiler keeps module-level
    # counters between compiles)
    sys.path.insert(0, str(ROOT))
    sys.setrecursionlimit(100000)
    from src.pystachy_compiler import diagnostics, driver, program, syntax
    from src.pystachy_compiler.dynamic import gen_tried_back
    from src.pystachy_compiler.gen import Gen

    stats = {"backouts": 0, "state": [], "marks": [], "nonfresh": []}
    if how != "plain" and decl:
        from src.pystachy_compiler.diagnostics import Rejoin

        class Forced(Rejoin):
            # a completed discover, taken as a restart that learns nothing
            pass

        learn, attempt_gen = driver.Facts.learn, driver.attempt_gen
        admit_program, carry = program.gen_admit_program, program.gen_normal_carry
        discover, typed = Gen.discover_program, Gen.typed_program
        forced = []
        made = {}

        def learn_nothing(self, g, retry):
            if not isinstance(retry, Forced):
                learn(self, g, retry)

        def attempt(facts, dirs, ext):
            made["new"] = lambda: attempt_gen(facts, dirs, ext)
            return attempt_gen(facts, dirs, ext)

        def discover_program(self, prepared):
            discover(self, prepared)
            if not forced and not self.rtmode and self.normal is not None:
                forced.append(True)
                stats["backouts"] += 1
                raise Forced()

        def typed_program(self, mods):
            try:
                return typed(self, mods)
            except Rejoin:
                if how == "restart":
                    self.normal = None  # (the driver then compiles from the start of prepare, as before rounds)
                raise

        held = {}
        if ungated:
            normalize = program.gen_normalize_program

            def normalize_ungated(self, mods, own):
                # (what normalizing read, hidden from prepare's gate until admission starts)
                tvdefs = normalize(self, mods, own)
                held["read"] = (self.hintread, self.hintscan, self.normalfact)
                self.hintread, self.hintscan, self.normalfact = {}, {}, ""
                return tvdefs

            program.gen_normalize_program = normalize_ungated

        def admit_at_mark(self, mods, own):
            if "read" in held:
                self.hintread, self.hintscan, self.normalfact = held.pop("read")
            if not self.rtmode and syntax.WRITING[0]:
                if how != "restart":
                    # (check reads these of the rounds alone: the restarts' compile is compared
                    # with them at each arrival, below)
                    new = vars(made["new"]())
                    memo = {}
                    # (only at a mark that a round may start from: none where normalizing read a fact)
                    for k, v in vars(self).items():
                        if (self.normal is not None and k not in ("pipeline", "normal") and k not in stats["nonfresh"]
                                and digest(v, memo, set()) != digest(new[k], memo, set())):
                            stats["nonfresh"].append(k)
                if state:
                    stats["marks"].append(digests(self, mods))
            return admit_program(self, mods, own)

        def carry_but_one(self, n):
            carry(self, n)
            self.opts = {}

        driver.Facts.learn, driver.attempt_gen = learn_nothing, attempt
        program.gen_admit_program = admit_at_mark
        Gen.discover_program, Gen.typed_program = discover_program, typed_program
        if control:
            program.gen_normal_carry = carry_but_one
    elif how == "backout" and admit:
        admit_once = program.gen_prep_admit

        def prep_admit(self, mods, own):
            if self.rtmode or not syntax.WRITING[0]:
                return admit_once(self, mods, own)
            line = self.line
            writes = len(syntax.WRITES)
            reads = [len(self.hintread), len(self.hintscan), self.hintn, len(diagnostics.OBJSTORE), len(self.ifmade)]
            before = snapshot(self) if state else None
            admit_once(self, mods, own)  # (a NeedHierarchy goes on to gen_admit_program, as the compiler's)
            if not control:
                program.gen_admission_back(self, line, writes, reads)
            stats["backouts"] += 1
            if before is not None:
                after = snapshot(self)
                for k in sorted(before.keys() | after.keys()):
                    if before.get(k) != after.get(k) and k not in ADMITTED:
                        stats["state"].append(first_difference(before.get(k), after.get(k), k))
            return admit_once(self, mods, own)

        program.gen_prep_admit = prep_admit
    elif how == "backout":
        compile_body = Gen.function
        depth = [0]

        def nested(self, f, body):
            depth[0] += 1
            try:
                return compile_body(self, f, body)
            finally:
                depth[0] -= 1

        def function(self, f, body):
            if depth[0] > 0 or self.drying > 0 or self.rtmode or self.pipeline.active != "discover" or f.name == "<module>":
                return nested(self, f, body)
            t = self.tried()
            # (the facts the pass learns, which a back-out keeps on purpose: joins found, and those
            # joins_again installs; put back here, so that the compile again is the first)
            hints, newhints = dict(self.hints), dict(self.newhints)
            nested(self, f, body)
            z = t.sizes
            if len(self.classes) != z[42] or len(self.specdone) != z[43] or len(self.nts) != z[44] or len(self.lazy) != z[45] or len(self.funcs) != z[46]:
                return None  # (declined_at's refusal: the program is compiled again instead)
            self.restore(t.fr)
            for k in [k for k in self.building if k not in t.building]:
                del self.building[k]
            while len(self.making) > t.making:
                self.making.pop()
            for k in [k for k in self.specing if k not in t.specing]:
                del self.specing[k]
            if not control:
                gen_tried_back(self, t)
            self.hints = hints
            self.newhints = newhints
            self.xtry = t.previous
            stats["backouts"] += 1
            return nested(self, f, body)

        Gen.function = function
    dirs = [str(Path(path).parent)]
    pathfile = Path(path).with_suffix(".path")
    if pathfile.exists():
        dirs += [str(ROOT / p) for p in pathfile.read_text().split()]
    dirs.append(str(ROOT / "lib"))
    status, ir = "ok", ""
    try:
        diagnostics.SRC = path
        # (the source as the driver reads it: driver.main)
        with open(path, "r", encoding=diagnostics.RAW, newline="") as f:
            source = f.read()
        ir = driver.compile_program(path, source, dirs, "")
    except SystemExit as e:
        status = f"exit {e.code}"
    except BaseException as e:
        status = f"{type(e).__name__}: {str(e)[:300]}"
    stats["status"] = status
    stats["ir"] = hashlib.sha256(ir.encode()).hexdigest()
    print("JSON " + json.dumps(stats))


# (the main module, this one and the modules child imports: the fork server imports them once,
# before any compile, and its children neither import nor run the main module again)
PRELOAD = list(dict.fromkeys(["__main__", __name__])) + [
    f"src.pystachy_compiler.{name}" for name in ("diagnostics", "driver", "program", "syntax", "dynamic", "gen")]
TIMEOUT = 1800  # (seconds a compile may take: one that takes longer is killed, and its case differs)
SERVER: dict[str, object] = {}
SERVING = threading.Lock()
FRESH = [False]  # (--fresh: a new process for each compile, as before the fork server)


def child_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
    env["PYSTACHY_IRCHECK"] = "0"
    return env


def server():
    # multiprocessing's fork server: a process started with the interpreter flags and environment
    # of a new one, which imports PRELOAD and forks each compile from itself, so that each starts
    # as a new process would once it had imported the compiler, without the start and imports of
    # one for each of the five compiles a program takes in --all
    with SERVING:
        if "context" not in SERVER:
            if str(ROOT) not in sys.path:
                sys.path.insert(0, str(ROOT))
            context = multiprocessing.get_context("forkserver")
            context.set_forkserver_preload(PRELOAD)
            saved = dict(os.environ)
            env = child_env()
            try:
                os.environ.clear()
                os.environ.update(env)
                multiprocessing.forkserver.ensure_running()
            finally:
                os.environ.clear()
                os.environ.update(saved)
            SERVER["context"] = context
        return SERVER["context"]


def forked(argv, out, err):
    # (in the fork server's child: the environment, directory, arguments and output files that
    # --fresh gives a new process; the environment again, in case the server was started again)
    env = child_env()
    os.environ.clear()
    os.environ.update(env)
    os.chdir(ROOT)
    for fd, name in ((1, out), (2, err)):
        f = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.dup2(f, fd)
        os.close(f)
    sys.argv = argv
    sys.exit(main())


def run(how, path, state, control, admit=False, decl=False, ungated=False, fresh=None):
    flags = (["--admit"] if admit else []) + (["--decl"] if decl else []) + (["--state"] if state else []) + (["--control"] if control else []) + (["--ungated"] if ungated else [])
    argv = [__file__, "--child", how] + flags + [path]
    if FRESH[0] if fresh is None else fresh:
        done = subprocess.run([sys.executable, "-I"] + argv, cwd=ROOT, env=child_env(), capture_output=True, text=True, timeout=TIMEOUT)
        stdout, stderr, ended = done.stdout, done.stderr, f"exit {done.returncode}"
    else:
        with tempfile.TemporaryDirectory() as tmp:
            names = os.path.join(tmp, "out"), os.path.join(tmp, "err")
            process = server().Process(target=forked, args=(argv, *names))
            process.start()
            process.join(TIMEOUT)
            ended = f"exit {process.exitcode}"
            if process.is_alive():
                process.kill()
                process.join()
                ended = f"killed after {TIMEOUT} s"
            stdout, stderr = (Path(name).read_text() if os.path.exists(name) else "" for name in names)
    lines = [ln for ln in stdout.splitlines() if ln.startswith("JSON ")]
    if len(lines) != 1:
        return {"status": f"no report ({ended}): {stderr[-300:]}", "ir": "", "backouts": 0, "state": [], "stderr": "",
                "marks": [], "nonfresh": [], "reported": False}
    out = json.loads(lines[0][5:])
    out["stderr"] = stderr
    out["reported"] = True
    return out


def unreported(name, result):
    # (a compile that crashed or was killed differs whatever the other compile did: two that
    # time out alike are not the same compile)
    return [] if result["reported"] else [f"{name} compile gave {result['status'][:200]}"]


def check(path, state, control, admit=False, decl=False, ungated=False, plain=None):
    if plain is None:
        plain = run("plain", path, False, False)
    backout = run("backout", path, state, control, admit, decl, ungated)
    problems = unreported("plain", plain) + unreported("backout", backout)
    if (plain["status"], plain["ir"], plain["stderr"]) != (backout["status"], backout["ir"], backout["stderr"]):
        problems.append(f"compiles differ: {plain['status'][:100]} / {backout['status'][:100]}")
    problems += ["state " + s for s in backout["state"]]
    if decl:
        problems += [f"g.{k} is not a new Gen's at mark A and no round carries it" for k in backout["nonfresh"] if k not in carried()]
    if decl and state:
        # (the same attempts, each compiled from the start of prepare, as before rounds)
        restart = run("restart", path, state, False, admit, decl)
        problems += unreported("restart", restart)
        if (restart["status"], restart["ir"], restart["stderr"]) != (backout["status"], backout["ir"], backout["stderr"]):
            problems.append(f"compiles differ from restarts: {restart['status'][:100]} / {backout['status'][:100]}")
        if len(restart["marks"]) != len(backout["marks"]):
            problems.append(f"arrivals at mark A: {len(restart['marks'])} with restarts, {len(backout['marks'])} with rounds")
        for i, (a, b) in enumerate(zip(restart["marks"], backout["marks"])):
            problems += [f"state {k} at arrival {i + 1} at mark A" for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
    return path, backout["backouts"], problems, backout["nonfresh"]


# (the modes --all checks, as their own options check them: name, options, what each backs out)
MODES = (("bodies", {}, "bodies backed out"), ("admit", {"admit": True}, "admissions taken back"),
         ("decl", {"decl": True}, "discovers sent back to mark A"))


def check_all(path, control):
    # (every mode, against one plain compile; --admit and --decl compare state too), and the seconds
    # of the plain compile and of each mode
    started = time.monotonic()
    plain = run("plain", path, False, False)
    results, seconds = [], [time.monotonic() - started]
    for name, flags, _ in MODES:
        started = time.monotonic()
        results.append(check(path, name != "bodies", control, plain=plain, **flags)[1:])
        seconds.append(time.monotonic() - started)
    return path, results, seconds


def main_all(programs, jobs, control, report):
    counts = {name: {"programs": len(programs), "same": len(programs), "backouts": 0, "seconds": 0.0} for name, _, _ in MODES}
    plain_seconds = 0.0
    seen = set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for path, results, seconds in pool.map(lambda p: check_all(p, control), programs):
            plain_seconds += seconds[0]
            for (name, _, what), (n, problems, nonfresh), spent in zip(MODES, results, seconds[1:]):
                counts[name]["backouts"] += n
                counts[name]["seconds"] += spent
                if name == "decl":
                    seen |= set(nonfresh)
                if problems:
                    counts[name]["same"] -= 1
                    print(f"DIFF {name} {path}: " + "; ".join(problems[:4]) + f" ({n} {what})", flush=True)
    # (seconds summed over the programs, which JOBS check at once)
    for name, _, what in MODES:
        c = counts[name]
        c["seconds"] = round(c["seconds"], 1)
        print(f"{name}: {c['same']} of {c['programs']} programs compile the same ({c['backouts']} {what}; {c['seconds']} s)")
    print(f"plain compiles: {round(plain_seconds, 1)} s, over {jobs} jobs")
    print("at mark A, not a new Gen's: " + " ".join(sorted(seen)))
    print("carried and nowhere other than a new Gen's: " + " ".join(sorted(set(carried()) - seen)))
    if report is not None:
        Path(report).write_text(json.dumps({"programs": len(programs), "jobs": jobs, "plain_seconds": round(plain_seconds, 1),
                                            "modes": counts}) + "\n")
    return 1 if any(c["same"] != c["programs"] for c in counts.values()) else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--child")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--state", action="store_true")
    ap.add_argument("--control", action="store_true")
    ap.add_argument("--ungated", action="store_true")
    ap.add_argument("--admit", action="store_true")
    ap.add_argument("--decl", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--report")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("programs", nargs="+")
    a = ap.parse_args()
    FRESH[0] = a.fresh
    if a.all and (a.admit or a.decl or a.state or a.ungated or a.child is not None):
        ap.error("--all checks every mode, --admit and --decl with --state")
    if a.report is not None and not a.all:
        ap.error("--report needs --all")
    if a.all:
        if not a.fresh:
            server()
        return main_all(a.programs, a.jobs, a.control, a.report)
    if a.state and not (a.admit or a.decl):
        ap.error("--state needs --admit or --decl")
    if a.admit and a.decl:
        ap.error("--admit and --decl are separate checks")
    if a.ungated and not a.decl:
        ap.error("--ungated needs --decl")
    if a.child is not None:
        child(a.child, a.programs[0], a.state, a.control, a.admit, a.decl, a.ungated)
        return 0
    if not a.fresh:
        server()
    what = "admissions taken back" if a.admit else "discovers sent back to mark A" if a.decl else "bodies backed out"
    differ = 0
    backouts = 0
    seen = set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for path, n, problems, nonfresh in pool.map(lambda p: check(p, a.state, a.control, a.admit, a.decl, a.ungated), a.programs):
            backouts += n
            seen |= set(nonfresh)
            if problems:
                differ += 1
                print(f"DIFF {path}: " + "; ".join(problems[:4]) + f" ({n} {what})", flush=True)
    print(f"{len(a.programs) - differ} of {len(a.programs)} programs compile the same ({backouts} {what})")
    if a.decl:
        # (what normalizing left other than a new Gen has it, in any of the programs, against the
        # fields a round carries: tools/test_compiler_state_backout.py)
        print("at mark A, not a new Gen's: " + " ".join(sorted(seen)))
        print("carried and nowhere other than a new Gen's: " + " ".join(sorted(set(carried()) - seen)))
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
