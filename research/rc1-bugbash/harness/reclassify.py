"""Reclassify saved runs: python3.13 -I reclassify.py RESULTDIR > results.tsv

Classes per binary: match, rejected, wrong, wrong-exc (same stdout, different final error
line), wrong-rc (same output, different exit status), crash (signal), timeout,
compiler-exc (compiler traceback after or instead of a diagnostic), irerr (typed-IR check).
"""
import os
import re
import sys

REJECT_RE = re.compile(r"^\S+\.py:\d+: error:|^\S+\.py: error:|^error:", re.M)
TB = "Traceback (most recent call last)"


def rd(d, mode):
    try:
        rc = open(os.path.join(d, mode + ".rc")).read().strip()
    except OSError:
        return None
    out = open(os.path.join(d, mode + ".out"), errors="replace").read()
    err = open(os.path.join(d, mode + ".err"), errors="replace").read()
    return (rc, out, err)


def last(err):
    lines = [l for l in err.strip().splitlines() if l.strip() and not l.startswith("<TIMEOUT")]
    return lines[-1].strip() if lines else ""


def classify(ref, got):
    if got is None:
        return "-"
    rc, out, err = got
    if "the fault is the compiler" in err or "compiler's own" in err or "typed-IR check" in err:
        if rc != "0":
            return "irerr"
    if rc == "timeout":
        return "timeout"
    if "pystachy_compiler" in err and TB in err:
        return "compiler-exc"
    irc = int(rc)
    if irc < 0 or irc in (134, 136, 137, 139):
        return "crash"
    rrc, rout, rerr = ref
    if irc != 0 and out == "" and REJECT_RE.search(err) and TB not in err:
        return "rejected"
    if out == rout:
        if rc != rrc:
            return "wrong-rc"
        if irc != 0 and last(err) != last(rerr):
            return "wrong-exc"
        return "match"
    return "wrong"


def main():
    root = sys.argv[1]
    print("probe\tcpython\tv0.14.0\trc1_jit\trc1_aot\trc1_gc_stress\trc1_opt_all")
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        ref = rd(d, "cpy")
        if ref is None:
            continue
        row = [name, "ok" if ref[0] == "0" else f"exit{ref[0]}"]
        row.append(classify(ref, rd(d, "v14")))
        row.append(classify(ref, rd(d, "rc1")))
        aot = rd(d, "rc1_aot")
        if aot is not None and aot[0] != "0" and REJECT_RE.search(aot[2]) and aot[1] == "":
            row.append("buildfail")
        else:
            row.append(classify(ref, aot))
        row.append(classify(ref, rd(d, "rc1_gc")))
        row.append(classify(ref, rd(d, "rc1_opt")))
        print("\t".join(row))


main()
