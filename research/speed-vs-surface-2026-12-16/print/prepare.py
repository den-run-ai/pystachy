"""Collect every figure the print report uses into print/data.json.

usage: python3 prepare.py
Reads the regenerated datasets (data/, export/data/perf_index.csv), the per-commit build records,
the blocker groups and census at the latest commit, the re-timings of movers, the idle-machine bootstraps and
self-compilations, the weekly CI cross-check, DWARF section sizes and the latest commit's probes. Fourth edition:
all 92 samples were timed in one run on 16 December.
"""
import collections
import csv
import json
import re
import sys
from pathlib import Path

S = Path("/tmp/claude-0/s/885079366924/scratchpad")
V = S / "v4"
sys.path.insert(0, str(V / "scripts"))
from classify import category  # noqa: E402

REPORT, HEAD = "1111-1943_8434a911", None  # REPORT: the last commit the first edition (12 November) measured
P2 = "1117-1034_3cf23d20"                      # P2: the second edition's last commit (v0.6.0-alpha.1, 17 November)
PREV = "1121-1151_4998521d"                    # PREV: the third edition's last commit (v0.7.0-alpha.2, 21 November)
BUILDS = {b["label"]: b for b in json.load(open(V / "raw/builds.json"))}

samples = sorted(json.load(open(V / "data/samples.json")), key=lambda r: r["date"])
HEAD = samples[-1]["label"]
pidx = {r["label"]: r for r in csv.DictReader(open(V / "export/data/perf_index.csv"))}
speed = json.load(open(V / "data/speedups.json"))
core = sorted({r["benchmark"] for r in speed if r["core"] and r["kind"] != "micro"})
micro = sorted({r["benchmark"] for r in speed if r["kind"] == "micro"})


def build(label):
    """Bootstrap of the pipeline build: the third edition's records for its 56 commits, this edition's for the rest."""
    return BUILDS[label]


rows = []
for s in samples:
    p = pidx[s["label"]]
    rows.append({
        "label": s["label"], "sha": s["sha"][:8], "date": s["date"], "release": s["release"] or "",
        "methods": s["methods_pass"], "language": s["pass_language"], "library": s["pass_library"],
        "differs": s["compiled_but_differs"],
        "ports": s["ports_working"], "upstream": s["upstream_compiled"],
        "core": float(p["core_index"]) if p["core_index"] else None,
        "micro": float(p["micro_index"]) if p["micro_index"] else None,
        "nbody_build": s["aot_build_nbody_s"], "richards_build": s["aot_build_richards_s"],
        "raytrace_build": s["aot_build_raytrace_s"], "jit_micro": s["jit_micro_median_s"],
        "bootstrap": round(build(s["label"])["build_s"], 1), "ir": s["compiler_ir_lines"],
        "runtime_py_ir": build(s["label"]).get("runtime_py_ir_lines"),
        "compiler_lines": s["compiler_lines"], "library_lines": s["library_lines"], "runtime_lines": s["runtime_lines"],
        "lang_blocked": {k: s[f"lang_blocked_{k}"] for k in ("library", "syntax", "typing", "dynamic", "other")},
        "blocked": {k: s[f"blocked_{k}"] for k in ("library", "syntax", "typing", "dynamic", "other")},
    })


def groups_file(path):
    out = []
    for line in open(path):
        g = re.match(r"(\w+)\s+(\d+)\s+language\s+(\d+)\s+files\s+(\d+)\s+(.*)$", line.rstrip())
        if g:
            out.append({"need": g[1], "methods": int(g[2]), "language": int(g[3]), "files": int(g[4]), "name": g[5]})
    return out


census = json.load(open(S / f"results/census-{HEAD}.json"))
cens = collections.defaultdict(list)
for name, v in census.items():
    if v["status"] != "compiled":
        cens[category(v["first_error"])].append(name)

speed_rows = [{"label": r["label"], "benchmark": r["benchmark"], "kind": r["kind"], "speedup": r["speedup"]} for r in speed]
retime = {}
for f in sorted(V.glob("raw/retime-*.json")):
    retime[f.stem[len("retime-"):]] = json.load(open(f))["results"]

def print_change(c):
    """A changes.json row as the print table shows it: interval, time, cause, evidence."""
    import datetime as dt
    d0, d1 = (dt.date.fromisoformat(c[k]) for k in ("from_date", "to_date"))
    interval = f"{d1.day} {d1:%b}" if d0 == d1 else (f"{d0.day}–{d1.day} {d1:%b}" if d0.month == d1.month
                                                        else f"{d0.day} {d0:%b}–{d1.day} {d1:%b}")
    f = (lambda v: f"{v:,.0f}") if max(c["before_ms"], c["after_ms"]) >= 100 else (lambda v: f"{v:.1f}")
    cause = c["change"].split(": ", 1)[-1]
    for w in ("lib/re", "startswith/endswith"):
        cause = cause.replace(w, f"<code>{w}</code>")
    name = c["benchmark"].replace("micro_", "") + (" (micro)" if c["benchmark"].startswith("micro_") else "")
    return {"benchmark": name, "interval": interval, "time": f"{f(c['before_ms'])} → {f(c['after_ms'])}",
            "cause": cause[0].upper() + cause[1:], "evidence": c["evidence"][0].upper() + c["evidence"][1:],
            "from_date": c["from_date"]}


def opt(rel):
    f = V / rel
    return json.load(open(f)) if f.exists() else None


data = {"samples": rows, "speedups": speed_rows, "core": core, "micro": micro, "report_label": REPORT, "head_label": HEAD,
        "prev_label": PREV, "p2_label": P2, "groups_prev": groups_file(V / f"raw/groups-{PREV[-8:]}.txt"),
        "groups_v80": groups_file(V / "raw/groups-1d98076f.txt"), "groups_v100": groups_file(V / "raw/groups-858926c6.txt"),
        "steps": opt("raw/progress-steps.json"), "weekly_ci": opt("raw/weekly-ci.json"),
        "debug": opt("raw/debug-sections.json"), "verify_old": opt("raw/verify-old.json"),
        "probes": opt("raw/probes.json"),
        "bootstrap_idle": json.load(open(V / "raw/bootstrap-idle.json")) if (V / "raw/bootstrap-idle.json").exists() else None,
        "agreement": json.load(open(V / "raw/edition-agreement.json")) if (V / "raw/edition-agreement.json").exists() else None,
        "selfcompile": json.load(open(V / "raw/selfcompile.json")) if (V / "raw/selfcompile.json").exists() else None,
        "changes": [print_change(c) for c in json.load(open(V / "data/changes.json"))],
        "groups": groups_file(V / f"raw/groups-{HEAD[-8:]}.txt"),
        "census_head": dict(cens), "retime": retime,
        "progress": json.load(open(V / "raw/progress-prev-to-head.json")),
        "change_shares": json.load(open(V / "raw/change_shares.json"))}
import subprocess  # noqa: E402
RANDOM = "MersenneTwister_TestBasicOps.test_randrange_bug_1590891"
prev_m = json.load(open(S / f"results/methods-{PREV}.json"))["records"]
data["random_at_prev"] = any(r["test"] == RANDOM and r["status"] in ("match", "match-python-int") for r in prev_m)
data["n_commits"] = int(subprocess.run(["git", "-C", "/home/user/pystachy", "rev-list", "--count",
                                        f"{PREV[-8:]}..{HEAD[-8:]}"], capture_output=True, text=True, check=True).stdout)
k5 = list(data["change_shares"])[4]
data["lib_share"] = f"{100 * data['change_shares'][k5]['share'].get('library', 0):.0f}%"
# Hand-written paragraphs that interpret measured results (movers, probes), written after the timing run from
# raw/retime-*.json and raw/probes.json, whose numbers they quote.
if (V / "print/text.json").exists():
    data.update(json.load(open(V / "print/text.json")))
json.dump(data, open(V / "print/data.json", "w"), indent=1, default=float)
head, rep = rows[-1], next(r for r in rows if r["label"] == PREV)
print("head", {k: head[k] for k in ("label", "methods", "language", "library", "ports", "upstream", "core", "micro",
                                     "nbody_build", "bootstrap", "jit_micro")})
print("report", {k: rep[k] for k in ("label", "methods", "language", "library", "ports", "upstream", "core", "micro",
                                      "nbody_build", "bootstrap", "jit_micro")})
print("census head", {k: len(v) for k, v in cens.items()})
