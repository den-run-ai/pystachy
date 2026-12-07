"""Check that backing out compiler work gives back everything it did (#1804, #1857).

Hosted, outside the compiler subset. The compiler compiles work again in place, from where it
started, instead of compiling the whole program again: Gen.declined_at and joins_again back out a
function body (Gen.tried_back and the frame, building, making and specing), and discover_again
rewinds all of discover (Gen.round_back). That is only right if the back-out takes back all the
work did. This tool compiles each program twice, in fresh processes: as the compiler does
("plain"), and backing out each such piece of work once it has completed and compiling it again
("backout"). Both compiles must print the same IR, messages and exit status.

By default every outermost body that discover compiles is backed out (those that made a class
or a function are left, as gen_function and declined_at refuse them); with --round, every
discover that completes is rewound to where it started (Gen.round_mark), and with --state the
generator's state is then also compared with a snapshot taken there, apart from the fields in
EXPECTED and FACTS. Rounds that Gen.discover_again takes itself are left as they are.

With --admit, every admission (program.py's gen_prep_admit) that completes is taken back to where
it started (gen_admission_back, as gen_admit_program does where admission asks for more hierarchies)
and runs again; with --state the state is compared as with --round, apart from the hierarchies
admission adds to (ADMITTED).

usage: python3 -I tools/compiler_state_backout.py [--round|--admit [--state]] [--jobs N] [--control] PROGRAM...
  --control  negative control: nothing is taken back but the frame (bodies) or nothing at all
             (--round, --admit), so programs whose work makes anything must differ
Prints a line per program that differs and a count; exits 1 if any differs.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent

# (written while discover runs and not part of what it computes: first-read locations kept for
# tools/inference_restarts.py, and flags discover_code sets again where it starts)
EXPECTED = {"hintwhere", "compiling", "modlevel"}
# (facts that discover learns and keeps, as the program's next pass would have them: joins that a
# function body's compile found and compiled it again with (joins_again), attempts declined where
# they were made (redeclined) and narrowings wanted. Compiling discover again with them from its
# start must give the same IR, which is checked)
FACTS = {"hints", "joinreplays", "newx", "xnot", "declined_here", "newwant", "xwant"}
# (module-level caches: of pure functions, or display names by specialization, which the driver
# keeps across a program's passes too)
# (what admission adds to and keeps when it runs again in place: program.py's gen_admit_program)
ADMITTED = {"g.hierarchies", "g.admitted_named", "g.admitted_here"}
PURE = {"ir.SLOT_NAMES", "ir.SLOT_FLAGS", "ir.SLOT_STACK", "ir.ADDRESSES", "ir.ONENUMS", "ir.TMPNAMES", "ir.PARAMS", "ir.PARAM_IDS",
        "specs.SPECSHOW", "templates.SPECSHOW", "utils.SPECSHOW"}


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
    out = {"g." + k: v for k, v in vars(g).items() if k not in EXPECTED and k not in FACTS}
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


def child(how, path, round_, state, control, admit=False):
    # (in a fresh process: the compiler keeps module-level counters between compiles)
    sys.path.insert(0, str(ROOT))
    sys.setrecursionlimit(100000)
    from src.pystachy_compiler import diagnostics, driver, program, syntax
    from src.pystachy_compiler.dynamic import gen_tried_back
    from src.pystachy_compiler.gen import Gen

    stats = {"backouts": 0, "state": []}
    if how == "backout" and admit:
        admit_once = program.gen_prep_admit

        def prep_admit(self, mods, own):
            if self.rtmode or not syntax.WRITING[0]:
                return admit_once(self, mods, own)
            line = self.line
            writes = len(syntax.WRITES)
            before = snapshot(self) if state else None
            admit_once(self, mods, own)  # (a NeedHierarchy goes on to gen_admit_program, as the compiler's)
            if not control:
                program.gen_admission_back(self, line, writes)
            stats["backouts"] += 1
            if before is not None:
                after = snapshot(self)
                for k in sorted(before.keys() | after.keys()):
                    if before.get(k) != after.get(k) and k not in ADMITTED:
                        stats["state"].append(first_difference(before.get(k), after.get(k), k))
            return admit_once(self, mods, own)

        program.gen_prep_admit = prep_admit
    elif how == "backout" and round_:
        mark, code = Gen.round_mark, Gen.discover_code
        at = {}

        def round_mark(self):
            r = mark(self)
            at["r"] = r
            return r

        def discover_code(self, prepared):
            if self.rtmode:
                return code(self, prepared)
            before = snapshot(self) if state else None
            code(self, prepared)  # (a Rejoin goes on to discover_again, as the compiler's)
            if not control:
                self.round_back(at["r"])
            stats["backouts"] += 1
            if before is not None:
                after = snapshot(self)
                for k in sorted(before.keys() | after.keys()):
                    if before.get(k) != after.get(k):
                        stats["state"].append(first_difference(before.get(k), after.get(k), k))
            return code(self, prepared)

        Gen.round_mark, Gen.discover_code = round_mark, discover_code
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
        ir = driver.compile_program(path, Path(path).read_text(), dirs, "")
    except SystemExit as e:
        status = f"exit {e.code}"
    except BaseException as e:
        status = f"{type(e).__name__}: {str(e)[:300]}"
    stats["status"] = status
    stats["ir"] = hashlib.sha256(ir.encode()).hexdigest()
    print("JSON " + json.dumps(stats))


def run(how, path, round_, state, control, admit=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
    env["PYSTACHY_IRCHECK"] = "0"
    flags = (["--round"] if round_ else []) + (["--admit"] if admit else []) + (["--state"] if state else []) + (["--control"] if control else [])
    args = [sys.executable, "-I", __file__, "--child", how] + flags + [path]
    done = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, timeout=1800)
    lines = [ln for ln in done.stdout.splitlines() if ln.startswith("JSON ")]
    if len(lines) != 1:
        return {"status": f"no report (exit {done.returncode}): {done.stderr[-300:]}", "ir": "", "backouts": 0, "state": [], "stderr": ""}
    out = json.loads(lines[0][5:])
    out["stderr"] = done.stderr
    return out


def check(path, round_, state, control, admit=False):
    plain = run("plain", path, False, False, False)
    backout = run("backout", path, round_, state, control, admit)
    problems = []
    if (plain["status"], plain["ir"], plain["stderr"]) != (backout["status"], backout["ir"], backout["stderr"]):
        problems.append(f"compiles differ: {plain['status'][:100]} / {backout['status'][:100]}")
    problems += ["state " + s for s in backout["state"]]
    return path, backout["backouts"], problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--child")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--round", action="store_true")
    ap.add_argument("--state", action="store_true")
    ap.add_argument("--control", action="store_true")
    ap.add_argument("--admit", action="store_true")
    ap.add_argument("programs", nargs="+")
    a = ap.parse_args()
    if a.state and not (a.round or a.admit):
        ap.error("--state needs --round or --admit")
    if a.round and a.admit:
        ap.error("--round and --admit are separate checks")
    if a.child is not None:
        child(a.child, a.programs[0], a.round, a.state, a.control, a.admit)
        return 0
    what = "discovers rewound" if a.round else "admissions taken back" if a.admit else "bodies backed out"
    differ = 0
    backouts = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for path, n, problems in pool.map(lambda p: check(p, a.round, a.state, a.control, a.admit), a.programs):
            backouts += n
            if problems:
                differ += 1
                print(f"DIFF {path}: " + "; ".join(problems[:4]) + f" ({n} {what})", flush=True)
    print(f"{len(a.programs) - differ} of {len(a.programs)} programs compile the same ({backouts} {what})")
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
