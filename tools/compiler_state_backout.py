"""Check that backing out a function body gives back everything its compile did (#1804, #1857).

Hosted, outside the compiler subset. Gen.declined_at backs a function body out (Gen.tried_back
and the frame, building, making and specing) where an optional attempt in it fails, and compiles
it again; that is only right if the back-out takes back all the body did. This tool compiles each
program twice, in fresh processes: as the compiler does ("plain"), and with every outermost body
that discover compiles backed out once it has compiled, as declined_at backs one out, and
compiled again ("backout"). Bodies that made a class or a function, and modules' code, are
left, as gen_function and declined_at refuse them. Both compiles must print the same IR, messages and exit status.

usage: python3 -I tools/compiler_state_backout.py [--jobs N] [--control] PROGRAM...
  --control  negative control: the registries are not taken back (only the frame), so programs
             whose bodies make anything must differ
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


def child(how, path, control):
    # (in a fresh process: the compiler keeps module-level counters between compiles)
    sys.path.insert(0, str(ROOT))
    sys.setrecursionlimit(100000)
    from src.pystachy_compiler import diagnostics, driver
    from src.pystachy_compiler.dynamic import gen_tried_back
    from src.pystachy_compiler.gen import Gen

    stats = {"backouts": 0}
    if how == "backout":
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
            # local_again installs at once; put back here, so that the compile again is the first)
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


def run(how, path, control):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
    env["PYSTACHY_IRCHECK"] = "0"
    args = [sys.executable, "-I", __file__, "--child", how] + (["--control"] if control else []) + [path]
    done = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, timeout=1800)
    lines = [ln for ln in done.stdout.splitlines() if ln.startswith("JSON ")]
    if len(lines) != 1:
        return {"status": f"no report (exit {done.returncode}): {done.stderr[-300:]}", "ir": "", "backouts": 0, "stderr": ""}
    out = json.loads(lines[0][5:])
    out["stderr"] = done.stderr
    return out


def check(path, control):
    plain = run("plain", path, False)
    backout = run("backout", path, control)
    same = (plain["status"], plain["ir"], plain["stderr"]) == (backout["status"], backout["ir"], backout["stderr"])
    return path, same, plain, backout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--child")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--control", action="store_true")
    ap.add_argument("programs", nargs="+")
    a = ap.parse_args()
    if a.child is not None:
        child(a.child, a.programs[0], a.control)
        return 0
    differ = 0
    backouts = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for path, same, plain, backout in pool.map(lambda p: check(p, a.control), a.programs):
            backouts += backout["backouts"]
            if not same:
                differ += 1
                print(f"DIFF {path}: {plain['status'][:100]} / {backout['status'][:100]} ({backout['backouts']} bodies backed out)", flush=True)
    print(f"{len(a.programs) - differ} of {len(a.programs)} programs compile the same ({backouts} bodies backed out)")
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
