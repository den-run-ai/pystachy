"""Executable sizes and the bytes of their DWARF (.debug_*) sections, per sampled commit.

usage: python3 debug_sections.py COMMITS.txt OUT.json
For each commit: the bootstrapped compiler (`wt/LABEL/pystachy`) and the AOT executables that the
analysis built from the 31 frozen workloads (`exe/LABEL/*`). Since v0.7.0-alpha.3 (#1710) `pystachy build`
gives a program's functions line tables unless PYSTACHY_DEBUG_LINES=0.
"""
import json, os, subprocess, sys
from pathlib import Path

S = Path("/tmp/claude-0/s/885079366924/scratchpad")


def debug_bytes(path):
    out = subprocess.run(["readelf", "-SW", str(path)], capture_output=True, text=True).stdout
    total = 0
    for line in out.splitlines():
        p = line.replace("[ ", "[").split()
        if len(p) > 6 and p[1].startswith(".debug"):
            total += int(p[5], 16)
    return total


res = {}
for line in open(sys.argv[1]):
    if not line.strip():
        continue
    label = line.split()[0]
    comp = S / f"wt/{label}/pystachy"
    row = {}
    if comp.exists():
        row["compiler_bytes"] = comp.stat().st_size
        row["compiler_debug_bytes"] = debug_bytes(comp)
    exes = {}
    d = S / f"exe/{label}"
    if d.is_dir():
        for f in sorted(d.iterdir()):
            if f.is_file() and os.access(f, os.X_OK):
                exes[f.name] = [f.stat().st_size, debug_bytes(f)]
    row["executables"] = exes
    res[label] = row
    print(label, row.get("compiler_bytes"), row.get("compiler_debug_bytes"), len(exes),
          exes.get("micro_nbody"), exes.get("nbody"))
json.dump(res, open(sys.argv[2], "w"), indent=1)
