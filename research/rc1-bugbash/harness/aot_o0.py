"""Rebuild rc.1-matching probes AOT at -O0 and compare with CPython's saved output.

Usage: python3.13 -I aot_o0.py RESULTDIR PROBEDIR [PROBEDIR...]
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

S = "/tmp/claude-0/s/626924090448/scratchpad"
RC1 = S + "/rc1/pystachy-v0.15.0-rc.1-linux-x86_64/bin/pystachy"
env = {k: v for k, v in os.environ.items() if not k.startswith("PYSTACHY_")}
env["PATH"] = "/usr/lib/llvm-18/bin:" + env["PATH"]
env["PYSTACHY_CACHE"] = S + "/cache/rc1o0"

resdir = sys.argv[1]
src = {}
for pd in sys.argv[2:]:
    for f in os.listdir(pd):
        if f.endswith(".py"):
            src[f[:-3]] = os.path.join(pd, f)
names = []
for line in open(os.path.join(resdir, "reclass.tsv")):
    cols = line.rstrip("\n").split("\t")
    if cols[0] != "probe" and cols[3] == "match" and cols[0] in src:
        names.append(cols[0])


def one(name):
    d = os.path.join(resdir, name)
    exe = os.path.join(d, "o0.exe")
    b = subprocess.run([RC1, "build", src[name], "-o", exe, "-O0"], env=env, cwd=d, capture_output=True, timeout=300)
    if b.returncode != 0:
        return name, "buildfail " + b.stderr.decode()[:200]
    try:
        r = subprocess.run([exe], cwd=d, capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
        rc, out = str(r.returncode), r.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        rc, out = "timeout", ""
    os.unlink(exe)
    cpy_out = open(os.path.join(d, "cpy.out")).read()
    cpy_rc = open(os.path.join(d, "cpy.rc")).read().strip()
    return name, "match" if (out == cpy_out and rc == cpy_rc) else f"DIFF rc={rc} cpy_rc={cpy_rc}"


with ThreadPoolExecutor(3) as ex:
    res = list(ex.map(one, names))
bad = [r for r in res if r[1] != "match"]
print(len(res), "built;", len(res) - len(bad), "match")
for r in bad:
    print(*r)
