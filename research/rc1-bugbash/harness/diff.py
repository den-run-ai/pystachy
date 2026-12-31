"""Differential runner: CPython vs v0.14.0 vs v0.15.0-rc.1 (JIT, then AOT/GC/OPT for rc.1).

Usage: python3.13 -I diff.py OUTDIR PROBE.py...
Writes OUTDIR/<name>/<mode>.{out,err,rc} and appends to OUTDIR/results.tsv.
"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

S = "/tmp/claude-0/s/626924090448/scratchpad"
RC1 = S + "/rc1/pystachy-v0.15.0-rc.1-linux-x86_64/bin/pystachy"
V14 = S + "/v14/pystachy-v0.14.0-linux-x86_64/bin/pystachy"
PY = "/usr/local/bin/python3.13"
TIMEOUT = 120
WORKERS = int(os.environ.get("DIFF_WORKERS", "3"))

BASE_ENV = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
BASE_ENV["PATH"] = "/usr/lib/llvm-18/bin:" + BASE_ENV.get("PATH", "")
BASE_ENV["PYTHONHASHSEED"] = "0"


def env_for(tag, extra=None):
    e = dict(BASE_ENV)
    e["PYSTACHY_CACHE"] = S + "/cache/" + tag
    if extra:
        e.update(extra)
    return e


def run(cmd, env, cwd):
    try:
        p = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as ex:
        out = (ex.stdout or b"").decode("utf-8", "replace")
        err = (ex.stderr or b"").decode("utf-8", "replace")
        return "timeout", out, err + "\n<TIMEOUT>"


def last_err_line(err):
    lines = [l for l in err.strip().splitlines() if l.strip() and not l.startswith("<TIMEOUT")]
    return lines[-1].strip() if lines else ""


REJECT_RE = re.compile(r"^\S+\.py:\d+: error:|^\S+\.py: error:|^error:", re.M)


def classify(ref, got):
    rc, out, err = got
    if "compiler's" in err or "fault is the compiler" in err or "typed-IR" in err or "internal error" in err.lower():
        if rc != 0:
            return "irerr"
    if rc == "timeout":
        return "timeout"
    if "pystachy_compiler" in err and "Traceback" in err:
        return "compiler-exc"
    if isinstance(rc, int) and (rc < 0 or rc in (134, 136, 137, 139)):
        return "crash"
    rrc, rout, rerr = ref
    if rc != 0 and out == "" and REJECT_RE.search(err) and "Traceback" not in err:
        return "rejected"
    if out == rout and (rc == 0) == (rrc == 0):
        if rc != 0 and last_err_line(err) != last_err_line(rerr):
            return "wrong-exc"
        return "match"
    return "wrong"


def save(d, mode, res):
    rc, out, err = res
    with open(os.path.join(d, mode + ".out"), "w") as f:
        f.write(out)
    with open(os.path.join(d, mode + ".err"), "w") as f:
        f.write(err)
    with open(os.path.join(d, mode + ".rc"), "w") as f:
        f.write(str(rc) + "\n")


def probe(outdir, path):
    path = os.path.abspath(path)
    name = os.path.splitext(os.path.basename(path))[0]
    d = os.path.join(outdir, name)
    os.makedirs(d, exist_ok=True)
    cwd = d
    ref = run([PY, "-I", path], BASE_ENV, cwd)
    save(d, "cpy", ref)
    v14 = run([V14, "run", path], env_for("v14"), cwd)
    save(d, "v14", v14)
    rc1 = run([RC1, "run", path], env_for("rc1"), cwd)
    save(d, "rc1", rc1)
    c14 = classify(ref, v14)
    c15 = classify(ref, rc1)
    extra = {"aot": "-", "gc": "-", "opt": "-"}
    if c15 == "match":
        exe = os.path.join(d, "prog.exe")
        b = run([RC1, "build", path, "-o", exe], env_for("rc1"), cwd)
        if b[0] != 0:
            save(d, "rc1_aot", b)
            extra["aot"] = "buildfail"
        else:
            a = run([exe], BASE_ENV, cwd)
            save(d, "rc1_aot", a)
            extra["aot"] = classify(ref, a)
            try:
                os.unlink(exe)
            except OSError:
                pass
        g = run([RC1, "run", path], env_for("rc1gc", {"PYSTACHY_GC_STRESS_PROGRAM": "1"}), cwd)
        save(d, "rc1_gc", g)
        extra["gc"] = classify(ref, g)
        o = run([RC1, "run", path], env_for("rc1opt", {"PYSTACHY_OPT": "-all"}), cwd)
        save(d, "rc1_opt", o)
        extra["opt"] = classify(ref, o)
    cpy_status = "ok" if ref[0] == 0 else "exc"
    row = "\t".join([name, cpy_status, c14, c15, extra["aot"], extra["gc"], extra["opt"]])
    return row


def main():
    outdir = os.path.abspath(sys.argv[1])
    os.makedirs(outdir, exist_ok=True)
    files = sys.argv[2:]
    with ThreadPoolExecutor(WORKERS) as ex:
        rows = list(ex.map(lambda p: probe(outdir, p), files))
    with open(os.path.join(outdir, "results.tsv"), "a") as f:
        for r in rows:
            f.write(r + "\n")
    for r in rows:
        print(r)


main()
