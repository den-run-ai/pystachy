"""Changes between consecutive samples: methods gained and lost, and rejected methods whose first error moved.

usage: python3 steps.py COMMITS.txt FROM_LABEL OUT.txt OUT.json
For each pair of consecutive commits from FROM_LABEL on, counts methods that start or stop passing and,
among methods rejected at both commits, those whose first compiler error text changed, by test file and by
the new error's first 100 characters. Messages that embed run-specific numbers count as changes too; the
JSON keeps the per-file counts so that a reader can set those aside.
"""
import collections, json, sys
from pathlib import Path

S = Path("/tmp/claude-0/s/885079366924/scratchpad")
LIST, FROM, OUT_TXT, OUT_JSON = sys.argv[1:5]
labels = [line.split()[0] for line in open(LIST) if line.strip()]
labels = labels[labels.index(FROM):]
P = ("match", "match-python-int")


def load(label):
    recs = json.load(open(S / f"results/methods-{label}.json"))["records"]
    return {(r["file"], r["test"]): r for r in recs}


out, rows = [], []
prev = load(labels[0])
for a, b in zip(labels, labels[1:]):
    cur = load(b)
    gained = sorted(k for k in cur if cur[k]["status"] in P and prev.get(k, {}).get("status") not in P)
    lost = sorted(k for k in cur if cur[k]["status"] not in P and prev.get(k, {}).get("status") in P)
    moved = [k for k in cur if cur[k]["status"] == "compile-error" and prev.get(k, {}).get("status") == "compile-error"
             and (cur[k].get("detail") or "") != (prev[k].get("detail") or "")]
    by_file = collections.Counter(k[0].replace("Lib/test/", "") for k in moved)
    by_err = collections.Counter((cur[k].get("detail") or "")[:100] for k in moved)
    status = collections.Counter((prev[k]["status"], cur[k]["status"]) for k in cur if k in prev and prev[k]["status"] != cur[k]["status"])
    pa = sum(1 for r in prev.values() if r["status"] in P)
    pb = sum(1 for r in cur.values() if r["status"] in P)
    rows.append({"from": a, "to": b, "pass": [pa, pb], "gained": [list(k) for k in gained], "lost": [list(k) for k in lost],
                 "status_changes": [[x, y, n] for (x, y), n in sorted(status.items())],
                 "first_error_moved": len(moved), "moved_by_file": by_file.most_common(), "moved_by_new_error": by_err.most_common(12)})
    out.append(f"== {a} -> {b}\npass {pa} -> {pb}: gained {len(gained)}, lost {len(lost)}; first error moved {len(moved)}")
    for k in gained:
        out.append(f"  + {k[0]} {k[1]}")
    for k in lost:
        out.append(f"  - {k[0]} {k[1]}")
    if moved:
        out.append(f"  moved by file: {by_file.most_common(8)}")
        out.append(f"  moved to: {by_err.most_common(5)}")
    prev = cur
Path(OUT_TXT).write_text("\n".join(out) + "\n")
json.dump(rows, open(OUT_JSON, "w"), indent=1)
print("wrote", OUT_TXT, len(rows), "steps")
