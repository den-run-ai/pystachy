"""Check that the rebuilt earlier samples reproduce the third edition's results.

usage: python3.13 -I verify_old.py V3_DIR COMMITS_OLD.txt OUT.json
Compares, per commit: each method's status code (raw/methods_matrix.csv.gz), the upstream census's compiled
files (raw/census.json), AOT/JIT correctness of the 31 frozen workloads (raw/perfprep.json) and the
compiler IR lines and binary size (raw/builds.json). A binary-size difference equal to the embedded checkout
paths times the scratch-path length difference (within section alignment) is reported as explained. MersenneTwister_TestBasicOps.test_randrange_bug_1590891
passes at random and is reported separately.
"""
import csv, gzip, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from classify import category  # noqa: E402

S = Path("/tmp/claude-0/s/885079366924/scratchpad")
# The third edition built in another scratch directory. Compilers that embed checkout paths in messages
# differ in size by (occurrences x path-length difference), give or take section alignment.
OLD_S = "/tmp/claude-0/-home-user-pystachy/878ad953-6ea7-597d-82db-1ba899e22ec2/scratchpad"
ALIGN = 64
V3, LIST, OUT = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
RANDOM = "MersenneTwister_TestBasicOps.test_randrange_bug_1590891"
CODE = {"match": "P", "match-python-int": "I", "differs": "D", "timeout": "T"}
REJ = {"library": "L", "syntax": "S", "typing": "Y", "dynamic": "M", "other": "O"}


def code(r):
    s = r["status"]
    return CODE[s] if s in CODE else REJ[category(r.get("detail", ""))]


rows = list(csv.reader(gzip.open(V3 / "raw/methods_matrix.csv.gz", "rt")))
head = rows[0]
cen3 = json.load(open(V3 / "raw/census.json"))
pp3 = json.load(open(V3 / "raw/perfprep.json"))
b3 = {b["label"]: b for b in json.load(open(V3 / "raw/builds.json"))}
report, bad = {}, 0
for line in open(LIST):
    if not line.strip():
        continue
    label = line.split()[0]
    m = S / f"results/methods-{label}.json"
    if not (S / f"results/perfprep-{label}.json").exists():
        report[label] = {"missing": True}
        continue
    col = head.index(label)
    old = {(r[0], r[1]): r[col] for r in rows[1:]}
    new = {(r["file"], r["test"]): code(r) for r in json.load(open(m))["records"]}
    diff = [[k[0], k[1], old.get(k), v] for k, v in new.items() if old.get(k) != v]
    rand = [d for d in diff if d[1] == RANDOM]
    diff = [d for d in diff if d[1] != RANDOM]
    c_new = sorted(k for k, v in json.load(open(S / f"results/census-{label}.json")).items() if v["status"] == "compiled")
    c_old = sorted(k for k, v in cen3[label].items() if v["status"] == "compiled")
    p_new = json.load(open(S / f"results/perfprep-{label}.json"))
    pdiff = [n for n in p_new if (bool(p_new[n].get("aot_correct")), bool(p_new[n].get("jit_correct")))
             != (bool(pp3[label].get(n, {}).get("aot_correct")), bool(pp3[label].get(n, {}).get("jit_correct")))]
    bn = json.load(open(S / f"results/build-{label}.json"))
    bdiff = {k: [b3[label].get(k), bn.get(k)] for k in ("compiler_ir_lines", "binary_bytes") if b3[label].get(k) != bn.get(k)}
    explained = {}
    if "binary_bytes" in bdiff:
        n_paths = (S / f"wt/{label}/pystachy").read_bytes().count(str(S).encode())
        expected = n_paths * (len(OLD_S) - len(str(S)))
        actual = bdiff["binary_bytes"][0] - bdiff["binary_bytes"][1]
        if n_paths and abs(actual - expected) <= ALIGN:
            explained["binary_bytes"] = {"embedded_paths": n_paths, "expected_delta": expected, "actual_delta": actual}
            del bdiff["binary_bytes"]
    report[label] = {"method_differences": diff, "random_method": rand, "census_same": c_new == c_old,
                     "census": [len(c_old), len(c_new)], "perf_correctness_differences": pdiff, "build_differences": bdiff,
                     "explained_by_checkout_path": explained,
                     "build_s": [round(b3[label]["build_s"], 1), round(bn["build_s"], 1)]}
    n = len(diff) + (c_new != c_old) + len(pdiff) + len(bdiff)
    bad += n
    print(label, "methods", len(diff), "random", len(rand), "census", "same" if c_new == c_old else f"{len(c_old)}->{len(c_new)}",
          "perf", len(pdiff), "build", bdiff or "same", f"(path-explained {explained})" if explained else "")
    for d in diff[:5]:
        print("   ", d)
json.dump(report, open(OUT, "w"), indent=1)
print("differences beyond the random method:", bad, "over", sum(1 for v in report.values() if "missing" not in v), "commits")
