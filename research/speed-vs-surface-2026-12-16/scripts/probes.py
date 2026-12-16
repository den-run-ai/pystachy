"""Summarize the latest commit's probes against its shipped results.

usage: python3.13 -I probes.py HEAD_LABEL OUT.json
Probes (results/methods-PROBE-HEAD.json): overlay (CPython's pure-Python stdlib on the import path), dynany (the
entry module opts in to dynamic Any with the pragma), optin (PYSTACHY_OPT_IN=dynamic-any) and fallback
(PYSTACHY_DYNAMIC_ANY_FALLBACK=1). For each: methods gained and lost (the random method set aside), rejected
counts, and how the methods the shipped build rejects with a library first error fare.
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from classify import category  # noqa: E402

S = Path("/tmp/claude-0/s/885079366924/scratchpad")
HEAD, OUT = sys.argv[1], sys.argv[2]
RANDOM = "MersenneTwister_TestBasicOps.test_randrange_bug_1590891"
PASS = ("match", "match-python-int")


def load(path):
    return {(r["file"], r["test"]): r for r in json.load(open(path))["records"]}


H = load(S / f"results/methods-{HEAD}.json")
keys = [k for k in H if k[1] != RANDOM]


def first(r):
    return r.get("detail", "").splitlines()[0][:160] if r.get("detail") else ""


out = {"head": HEAD, "head_pass": sum(1 for k in keys if H[k]["status"] in PASS),
       "head_rejected": sum(1 for k in keys if H[k]["status"] == "compile-error"), "probes": {}}
for name in ("overlay", "dynany", "optin", "fallback"):
    p = S / f"results/methods-{name}-{HEAD}.json"
    if not p.exists():
        continue
    m = load(p)
    gained = [k for k in keys if m[k]["status"] in PASS and H[k]["status"] not in PASS]
    lost = [k for k in keys if m[k]["status"] not in PASS and H[k]["status"] in PASS]
    lib = [k for k in keys if H[k]["status"] == "compile-error" and category(H[k].get("detail", "")) == "library"]
    lib_after = collections.Counter(
        "pass" if m[k]["status"] in PASS else
        (f"rejected: {category(m[k].get('detail', ''))}" if m[k]["status"] == "compile-error" else m[k]["status"])
        for k in lib)
    status = collections.Counter((H[k]["status"], m[k]["status"]) for k in keys if H[k]["status"] != m[k]["status"])
    nxt = collections.Counter(first(m[k]) for k in lib if m[k]["status"] == "compile-error"
                              and category(m[k].get("detail", "")) != "library")
    out["probes"][name] = {
        "pass": sum(1 for k in keys if m[k]["status"] in PASS),
        "rejected": sum(1 for k in keys if m[k]["status"] == "compile-error"),
        "gained": [list(k) for k in gained], "lost": [list(k) for k in lost],
        "gained_by_file": collections.Counter(Path(k[0]).name for k in gained).most_common(),
        "lost_by_file": collections.Counter(Path(k[0]).name for k in lost).most_common(),
        "lost_how": collections.Counter(m[k]["status"] for k in lost).most_common(),
        "lost_first_errors": collections.Counter(first(m[k]) for k in lost).most_common(8),
        "status_changes": [[a, b, n] for (a, b), n in status.most_common()],
        "library_blocked": len(lib), "library_blocked_after": lib_after.most_common(),
        "library_next_errors": nxt.most_common(8)}
    q = out["probes"][name]
    print(f"{name:9} pass {q['pass']} (+{len(gained)} -{len(lost)}) rejected {q['rejected']} of head {out['head_rejected']};"
          f" library-blocked {len(lib)} -> {dict(lib_after)}")
json.dump(out, open(OUT, "w"), indent=1)
