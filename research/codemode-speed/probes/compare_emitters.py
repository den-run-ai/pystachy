"""compare_emitters.py CHECKOUT OLD NEW [--env K=V ...] [--jobs N] [GLOB...]: run two native Wasm emitters
(build/wasm/wasm_from_source) on each corpus program and report any difference in exit status, module
bytes or stderr. Default programs: tests/programs/*/*.py. Prints a summary line; exits 1 on a difference."""
import argparse
import concurrent.futures
import glob
import os
import subprocess
import sys
import tempfile


def run(emitter, program, env, out):
    r = subprocess.run([emitter, program, out], env=env, capture_output=True, timeout=600)
    data = open(out, "rb").read() if os.path.exists(out) else b""
    if os.path.exists(out):
        os.unlink(out)
    return r.returncode, data, r.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("checkout")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("globs", nargs="*")
    a = ap.parse_args()
    root = os.path.abspath(a.checkout)
    programs = sorted({p for g in (a.globs or ["tests/programs/*/*.py"]) for p in glob.glob(os.path.join(root, g))})
    base = {k: v for k, v in os.environ.items() if not k.startswith(("PYSTACHY_", "WASM_"))}
    base["PYSTACHY_HOME"] = root
    for kv in a.env:
        k, v = kv.split("=", 1)
        base[k] = v
    tmp = tempfile.mkdtemp()

    def one(index_program):
        index, program = index_program
        env = dict(base)
        path = program[:-3] + ".path"
        if os.path.exists(path):
            env["PYSTACHY_PATH"] = ":".join(os.path.join(root, p) for p in open(path).read().strip().split(":"))
        old = run(a.old, program, env, os.path.join(tmp, f"o{index}.wasm"))
        new = run(a.new, program, env, os.path.join(tmp, f"n{index}.wasm"))
        return program, old, new

    same = differ = 0
    statuses = {}
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for program, old, new in pool.map(one, enumerate(programs)):
            statuses[old[0]] = statuses.get(old[0], 0) + 1
            if old == new:
                same += 1
            else:
                differ += 1
                what = [n for n, x, y in zip(("status", "module", "stderr"), old, new) if x != y]
                print(f"DIFFER {os.path.relpath(program, root)}: {', '.join(what)} (status {old[0]} -> {new[0]})")
    print(f"{len(programs)} programs, {same} identical, {differ} differ; old statuses {dict(sorted(statuses.items()))}"
          f"; env {' '.join(a.env) or '(default)'}")
    sys.exit(1 if differ else 0)


main()
