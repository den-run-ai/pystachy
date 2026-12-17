"""Write the research folder's README.md from the regenerated data (every figure it quotes is computed here).

usage: python3 readme.py V4_DIR OUT.md
Reads V4_DIR/data/*.json, export/data/perf_index.csv, raw/ (re-timings, idle bootstraps, self-compilations,
progress, steps, groups, change shares, edition agreement, weekly CI, debug sections, earlier-sample checks)
and the per-commit results under the scratch directory.
"""
import csv
import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

V, OUT = Path(sys.argv[1]), Path(sys.argv[2])
S = V.parent
REPO = "/home/user/pystachy"
samples = sorted(json.load(open(V / "data/samples.json")), key=lambda r: r["date"])
L = {s["label"]: s for s in samples}
ix = {r["label"]: r for r in csv.DictReader(open(V / "export/data/perf_index.csv"))}
first, last = samples[0], samples[-1]
REP, P2, PREV, HEAD = "1111-1943_8434a911", "1117-1034_3cf23d20", "1121-1151_4998521d", last["label"]
rep, p2, prev = L[REP], L[P2], L[PREV]
rel = {s["release"]: s for s in samples if s["release"]}
a2, a5 = rel["v0.1.0-alpha.2"], L["1111-1528_b2182a4f"]
a3, v70, v80, v90, v100, v110 = (rel[t] for t in ("v0.7.0-alpha.3", "v0.7.0", "v0.8.0", "v0.9.0", "v0.10.0", "v0.11.0"))
NEW = [s for s in samples if s["date"] > prev["date"]]
P = json.load(open(V / "raw/progress-prev-to-head.json"))
STEPS = json.load(open(V / "raw/progress-steps.json"))
BI = {r["label"]: r for r in json.load(open(V / "raw/bootstrap-idle.json"))["runs"] if r["ok"]}
AG = json.load(open(V / "raw/edition-agreement.json"))
CS = json.load(open(V / "raw/change_shares.json"))
W = json.load(open(V / "raw/weekly-ci.json"))
DBG = json.load(open(V / "raw/debug-sections.json"))
VO = json.load(open(V / "raw/verify-old.json"))
SCD = json.load(open(V / "raw/selfcompile.json"))["results"]
KINDS = ("library", "syntax", "typing", "dynamic", "other")
RANDOM = "MersenneTwister_TestBasicOps.test_randrange_bug_1590891"
PASS = ("match", "match-python-int")


def groups(path):
    out = []
    for line in open(path):
        g = re.match(r"(\w+)\s+(\d+)\s+language\s+(\d+)\s+files\s+(\d+)\s+(.*)$", line.rstrip())
        if g:
            out.append({"need": g[1], "methods": int(g[2]), "name": g[5]})
    return out


def git(*args):
    return subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True, check=True).stdout


GH, GP = groups(V / "raw/groups-f96efe15.txt"), groups(V / "raw/groups-4998521d.txt")
G80, G100 = groups(V / "raw/groups-1d98076f.txt"), groups(V / "raw/groups-858926c6.txt")
need = lambda G, k: sum(g["methods"] for g in G if g["need"] == k)
gn = lambda G, p: next((g["methods"] for g in G if g["name"].startswith(p)), 0)
rej = lambda s: sum(s[f"blocked_{k}"] for k in KINDS)
fx = lambda v: f"{float(v):.2f}" if v not in (None, "") else "—"
build = lambda s: f"{s['aot_build_nbody_s']:.2f} s"
bres = lambda lab: json.load(open(S / f"results/build-{lab}.json"))
share = lambda k, a: f"{100 * CS[k]['share'].get(a, 0):.0f}%"
K = list(CS)
k4, k5 = K[3], K[4]
exe = lambda lab, b="micro_nbody": json.load(open(S / f"results/perfprep-{lab}.json"))[b]["exe_bytes"]
speed = json.load(open(V / "data/speedups.json"))
core = sorted({r["benchmark"] for r in speed if r["kind"] == "pyperformance" and r["core"]})
pct = lambda v: f"{100 * v:+.0f}%".replace("-", "−")
SC = lambda lab, k: min(x["wall_s"] for x in SCD[lab][k] if x["ok"])
def SCR(lab, k):
    lo, hi = (f(x["wall_s"] for x in SCD[lab][k] if x["ok"]) for f in (min, max))
    return f"{lo:.1f} s" if f"{lo:.1f}" == f"{hi:.1f}" else f"{lo:.1f} to {hi:.1f} s"
methods = lambda lab: {(r["file"], r["test"]): r for r in json.load(open(S / f"results/methods-{lab}.json"))["records"]}
rand_pass = lambda lab: methods(lab)[("Lib/test/test_random.py", RANDOM)]["status"] in PASS
det = lambda s: s["methods_pass"] - rand_pass(s["label"])
day = lambda s: f"{int(s['date'][8:10])} {('October', 'November', 'December')[int(s['date'][5:7]) - 10]}"
mb = lambda b: f"{b / 1e6:.1f} MB"

# --- repository counts for the period ----------------------------------------------------------------------------
rng = f"{prev['sha']}..{last['sha']}"
n_commits = int(git("rev-list", "--count", rng))
fp = git("log", "--first-parent", "--format=%P", rng).splitlines()
n_fp, n_merges = len(fp), sum(1 for p in fp if len(p.split()) > 1)
subjects = git("log", "--format=%s", rng)
prs = set(re.findall(r"Merge pull request #(\d+)|Merge #(\d+)|\(#(\d+)\)", subjects))
n_prs = len({next(x for x in t if x) for t in prs})
tags_all = [t for t in git("tag", "--merged", last["sha"]).split() if t.startswith("v")]
tags_new = [t for t in git("tag", "--merged", last["sha"], "--no-merged", prev["sha"]).split() if t.startswith("v")]
sampled_shas = {s["sha"][:10] for s in samples}   # samples.json keeps ten hex digits
tag_sha = {t: git("rev-list", "-n1", t).strip() for t in tags_all}
tags_sampled = sum(1 for t in tags_all if tag_sha[t][:10] in sampled_shas)
rt_lines = lambda sha, f: git("show", f"{sha}:{f}").count("\n")

# --- census cross-check: deterministic counts (the random method set aside) ---------------------------------------
# tests/upstream/core-sweep.md at f96efe15: match including promoting ints, and promoting ints alone (8 when the
# unseeded method matched, 7 otherwise).
CENSUS = {"v0.7.0-rc.2": (686, 7), "v0.7.0": (687, 7), "v0.8.0-rc.1": (688, 8), "v0.8.0": (687, 7),
          "v0.9.0-rc.2": (689, 7), "v0.9.0": (689, 7), "v0.10.0-rc.2": (689, 7), "v0.10.0": (690, 8), "v0.11.0-rc.1": (689, 7)}
census_ok = all(det(rel[t]) == m - (pi == 8) for t, (m, pi) in CENSUS.items())
toggles = sum(1 for s in STEPS if any(k[1] == RANDOM for k in s["gained"] + s["lost"]))

# --- first errors that moved --------------------------------------------------------------------------------------
NOISE = {"test_defaultdict.py", "test_weakref.py"}   # three messages embed the checkout path
moved = [(s["to"], sum(n for f, n in s["moved_by_file"] if f not in NOISE), s["moved_by_file"]) for s in STEPS]
moved_big = [(lab, n, mf) for lab, n, mf in moved if n >= 10]
moved_small = sum(n for lab, n, mf in moved if n < 10)
a3_moved = next(m for m in moved if m[0] == a3["label"])
hp = next(m for m in moved if m[0] == rel["v0.11.0-alpha.2"]["label"])
mf = lambda m, f: dict(m[2]).get(f, 0)
st_a3 = next(s for s in STEPS if s["to"] == a3["label"])
r2d = sum(n for x, y, n in st_a3["status_changes"] if x == "compile-error" and y == "differs")

# --- probes at the latest commit ----------------------------------------------------------------------------------
H = methods(HEAD)


def probe(name):
    p = S / f"results/methods-{name}-{HEAD}.json"
    if not p.exists():
        return None
    m = {(r["file"], r["test"]): r for r in json.load(open(p))["records"]}
    keys = [k for k in H if k[1] != RANDOM]
    gained = [k for k in keys if m[k]["status"] in PASS and H[k]["status"] not in PASS]
    lost = [k for k in keys if m[k]["status"] not in PASS and H[k]["status"] in PASS]
    rejected = sum(1 for k in keys if m[k]["status"] == "compile-error")
    return {"gained": gained, "lost": lost, "rejected": rejected,
            "head_rejected": sum(1 for k in keys if H[k]["status"] == "compile-error")}


PR_ = {n: probe(n) for n in ("overlay", "dynany", "optin", "fallback")}

# --- weekly CI: the workflow rebuilds its reference 80840d26 in every run; workloads that ran cleanly in all runs ---
wruns = list(W["runs"])
wok = lambda x: x and x.get("result") == "ok" and x["base_ms"] >= 1 and x["head_ms"] > 0
wcommon = [k for k in W["runs"][wruns[0]]["workloads"] if all(wok(W["runs"][r]["workloads"].get(k)) for r in wruns)]


def wgeo(run, prefix):
    import math
    xs = [W["runs"][run]["workloads"][k]["head_ms"] / W["runs"][run]["workloads"][k]["base_ms"] for k in wcommon if k.startswith(prefix)]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)), len(xs)


wp = [wgeo(r, "pyperformance/") for r in wruns]
wb = [wgeo(r, "bench/") for r in wruns]


def wratio(run, k):
    x = W["runs"][run]["workloads"][k]
    return x["head_ms"] / x["base_ms"]


# The reference is the same commit in every run, so its own times measure the machine: the geometric mean of its
# times against the first run's. Runs whose reference times differ by more than 5% ran on another kind of runner.
def wref(run):
    import math
    w0, ws = W["runs"][wruns[0]]["workloads"], W["runs"][run]["workloads"]
    return math.exp(sum(math.log(ws[k]["base_ms"] / w0[k]["base_ms"]) for k in wcommon) / len(wcommon))


wsame = lambda a, b: abs(wref(a) / wref(b) - 1) < 0.05


# --- gc-self on CI ------------------------------------------------------------------------------------------------
GCS = {}
for line in open(V / "raw/gcself-ci.txt"):
    g = re.match(r"(\w{12}) .*gc-self, (x86_64|aarch64)\).*pass\s+([\d.]+)s", line)
    if g:
        GCS.setdefault(g[1][:8], {})[g[2]] = float(g[3])
gcs = lambda sha: f"{GCS[sha[:8]]['x86_64']:.0f} and {GCS[sha[:8]]['aarch64']:.0f} s"

# --- speed: the timing run (perf_index.csv, raw/timing.json), the 15-run re-timings (raw/retime-*.json), weekly CI --
import statistics  # noqa: E402

RT = {p.stem[len("retime-"):]: json.load(open(p))["results"] for p in sorted((V / "raw").glob("retime-*.json"))}
rt = lambda b, lab: RT[b][lab]["median_ms"]
rtc = lambda b, a, z: pct(rt(b, z) / rt(b, a) - 1)
rtu = lambda b, a, z: f"{abs(100 * (rt(b, z) / rt(b, a) - 1)):.0f}%"   # unsigned, beside "faster" or "slower"
TM = json.load(open(V / "raw/timing.json"))
tkey = lambda b: "wall" if b.startswith("micro_") else "loop"
tmed = lambda b, lab, t=TM: statistics.median(r[tkey(b)] for r in t["aot"][b][lab] if r.get("ok")) * 1000
runc = lambda b: pct(tmed(b, HEAD) / tmed(b, PREV) - 1)
fi = lambda lab, k: float(ix[lab][k])
newc = [fi(s["label"], "core_index") for s in NEW if ix[s["label"]]["core_index"]]
newm = [fi(s["label"], "micro_index") for s in NEW if ix[s["label"]]["micro_index"]]
I1, A1, E1 = "1130-2136_32673244", "1201-2314_1d133f47", "1202-0951_eba8fa94"   # the two December integration steps
F1, J1, D1, A3 = "1208-2345_fc8db41f", "1209-0744_3fc35910", "1210-1817_d3ee86c9", "1123-0258_e124b71e"
# The third edition's run (committed beside this folder) against this one: CPython and v0.7.0-alpha.2 on `float`
T3 = json.load(open(Path(REPO) / "research/speed-vs-surface-2026-11-22/raw/timing.json"))
# Weekly CI: its five runs used two kinds of runner (wref), so only runs of one kind are compared: 32673244 (30
# November) to f96efe15, and a130cf51 (23 November) to 554f1d0f (7 December). a130cf51 to f96efe15 crosses kinds.
wa, wz = "a130cf51", "f96efe15"
wkz = [r for r in wruns if wsame(r, wz)]
wka = [r for r in wruns if not wsame(r, wz)]
wz0, wa1 = wkz[0], wka[-1]
assert (wz0, wa1) == ("32673244", "554f1d0f") and wa in wka, (wkz, wka)
wg = lambda r, p: wgeo(r, p)[0]
pct1 = lambda v: f"{100 * v:+.1f}%".replace("-", "−")
wgm = lambda a, z, p, f=pct1: f(wg(z, p) / wg(a, p) - 1)
wmv = lambda a, z, k, f=pct1: f(wratio(z, k) / wratio(a, k) - 1)
wrefk = lambda rs: (min(wref(r) for r in rs), max(wref(r) for r in rs))
wperk = sorted(W["runs"][wz]["workloads"][k]["base_ms"] / W["runs"][wa1]["workloads"][k]["base_ms"] for k in wcommon)
wnb = lambda rs: [wratio(r, "pyperformance/nbody") for r in rs]
wcode = lambda rs: ", ".join(f"`{r}`" for r in rs[:-1]) + f" and `{rs[-1]}`"
import math  # noqa: E402
bn_share = (sum(math.log(tmed(b, HEAD) / tmed(b, PREV)) for b in ("barnes_hut", "nbody")) / len(core)
            / -math.log(fi(HEAD, "core_index") / fi(PREV, "core_index")))
SPEED = f"""Run-time speed held. The core ports' index was {fx(ix[PREV]['core_index'])}× CPython 3.13 at v0.7.0-alpha.2 and
{fx(ix[HEAD]['core_index'])}× at {last['release']}, the microbenchmark index {fx(ix[PREV]['micro_index'])}× and {fx(ix[HEAD]['micro_index'])}×; the {len(NEW)} new samples range
from {min(newc):.2f}× to {max(newc):.2f}× and from {min(newm):.2f}× to {max(newm):.2f}×. {bn_share:.0%} of the core index's
{pct(fi(HEAD, 'core_index') / fi(PREV, 'core_index') - 1)} comes from the times of `barnes_hut` ({runc('barnes_hut')}) and `nbody`
({runc('nbody')}) at the latest commit. Re-timed 15 times, interleaved and pinned (`raw/retime-*.json`), both ran as
fast as on 21 November ({rt('barnes_hut', PREV):.1f} and {rt('barnes_hut', HEAD):.1f} ms; {rt('nbody', PREV):.1f} and
{rt('nbody', HEAD):.1f} ms), and `go`, `hexiom`, `spectral_norm` and `sieve` moved by {max(abs(rt(b, HEAD) / rt(b, PREV) - 1) for b in ('go', 'hexiom', 'spectral_norm', 'micro_sieve')) * 100:.1f}% or less.

The re-timings confirm steps at three integration merges, none bisected. Neither `lib/re` nor the JSON modules
changed at them (apart from six lines of `json.py` on 9 December); each moved runtime code from `runtime.c` into
compiled `runtime.py`. The v0.8.0-alpha.2 integration (1 December; #1828, #1840, #1848) made `comprehensions`
{rtu('comprehensions', I1, A1)} faster ({rt('comprehensions', I1):.1f} to {rt('comprehensions', A1):.1f} ms), `fannkuch` {rtu('fannkuch', I1, A1)} and `json_dumps`
{rtu('json_dumps', A3, A1)} faster, and `regex_dna` {rtu('regex_dna', PREV, A1)} slower. v0.8.0-alpha.3's runtime batch (2 December;
#1850, #1851, #1852, #1857, #1869) moved `regex_dna` {rtc('regex_dna', A1, E1)} and `regex_effbot` {rtc('regex_effbot', A1, E1)}, and
v0.10.0-alpha.1's landings (9 December; #1993, #1999) made `regex_dna` {rtu('regex_dna', F1, J1)}, `regex_effbot`
{rtu('regex_effbot', F1, J1)} and `json_loads` {rtu('json_loads', A1, J1)} slower; v0.11.0-alpha.3 took back part of the last
({rt('json_loads', J1):.0f} to {rt('json_loads', D1):.0f} ms). From 21 November to {last['release']}, net: `comprehensions`
{rtc('comprehensions', PREV, HEAD)}, `fannkuch` {rtc('fannkuch', PREV, HEAD)}, `json_dumps` {rtc('json_dumps', PREV, HEAD)}, `bpe_tokeniser`
{rtc('bpe_tokeniser', PREV, HEAD)} (within its spread), `regex_dna` {rtc('regex_dna', PREV, HEAD)}, `regex_effbot` {rtc('regex_effbot', PREV, HEAD)}
and `json_loads` {rtc('json_loads', PREV, HEAD)}; of these, only `regex_dna` and `regex_effbot` are in the core index.

The project's weekly performance workflow times main against the fixed commit `{W['reference'][:8]}`, which it rebuilds
in every run, on GitHub runners (`raw/weekly-ci.json`). Its {['no', 'one', 'two', 'three', 'four', 'five', 'six'][len(wruns)]} runs did not all get the same kind of machine.
The reference's own times, which only the machine changes, were within
{100 * (wrefk(wka)[1] / wrefk(wka)[0] - 1):.0f}% of each other in the runs at {wcode(wka)} and
{100 * (wrefk(wkz)[0] / wrefk(wka)[1] - 1):.0f} to {100 * (wrefk(wkz)[1] / wrefk(wka)[0] - 1):.0f}% longer in the runs at {wcode(wkz)}, by
{wperk[0]:.2f}× to {wperk[-1]:.2f}× depending on the workload, and main's time relative to the reference moves with
them (`nbody` {min(wnb(wka)):.2f} to {max(wnb(wka)):.2f} on the first kind of runner, {min(wnb(wkz)):.2f} and {max(wnb(wkz)):.2f} on the second).
On one kind of runner main moved little: from `{wz0}` (30 November) to `{wz}` by {wgm(wz0, wz, 'pyperformance/')} over
{wgeo(wz, 'pyperformance/')[1]} ports and {wgm(wz0, wz, 'bench/')} over {wgeo(wz, 'bench/')[1]} other benchmarks, and from `{wa}` (23 November) to `{wa1}`
(7 December) by {wgm(wa, wa1, 'pyperformance/')} and {wgm(wa, wa1, 'bench/')}. From 30 November it agrees with the re-timings on
`fannkuch` ({wmv(wz0, wz, 'pyperformance/fannkuch', pct)}, against {rtc('fannkuch', I1, HEAD)} re-timed) and `nbody` ({wmv(wz0, wz, 'pyperformance/nbody')}; re-timed
{rt('nbody', PREV):.1f} ms on 21 November and {rt('nbody', HEAD):.1f} ms at {last['release']}) but not on `regex_effbot`
({wmv(wz0, wz, 'pyperformance/regex_effbot')}; re-timed {rt('regex_effbot', A1):.1f} ms on 1 December and {rt('regex_effbot', HEAD):.1f} ms). Compared across
kinds, from `{wa}` to `{wz}`, the workflow reads {wgm(wa, wz, 'pyperformance/', pct)} and {wgm(wa, wz, 'bench/', pct)}, with `nbody` at
{wmv(wa, wz, 'pyperformance/nbody', pct)}; the first version of this edition (`feaddf1e`) took that comparison as disagreement
with the re-timings. The microbenchmarks did not move: `words`
took {tmed('micro_words', PREV):.1f} ms at v0.7.0-alpha.2 and {tmed('micro_words', HEAD):.1f} ms at {last['release']} (#1301 stays
open), `fib` {tmed('micro_fib', PREV):.1f} and {tmed('micro_fib', HEAD):.1f} ms, and JIT runs of the six took a median of
{prev['jit_micro_median_s']:.2f} s and {last['jit_micro_median_s']:.2f} s."""
SPEED = "\n\n".join(textwrap.fill(" ".join(par.split()), 110, break_on_hyphens=False) for par in SPEED.split("\n\n"))
HOSTS = (f"this VM ran CPython's `float` in {tmed('float', 'cpython'):.1f} ms against {tmed('float', 'cpython', T3):.1f} ms in the "
         f"third edition's run, and v0.7.0-alpha.2's executable in {tmed('float', PREV):.1f} against "
         f"{tmed('float', PREV, T3):.1f} ms")

dc = lambda lab: DBG[lab]
nb = lambda lab: dc(lab)["executables"]["micro_nbody"]
w = []
w.append(f"""# Speed and Python surface across Pystachy's history, fourth edition (2026-12-16)

Raw evaluation for a research branch; not for merging into `main` (`research/` is rejected by
`tools/check_repository_hygiene.py` on production branches). Prepared with an AI coding agent at the
repository owner's request.

This edition extends the third (`research/speed-vs-surface-2026-11-22`), second and first editions, all
left unchanged, through `main` `{last['sha'][:8]}` ({last['release']}, {day(last)} 2026), with the same inputs and harness.
It measures {len(samples)} commits and times all of them again in one run, so its speed numbers differ slightly
from earlier editions'. On 16 December main took seven more merges toward an untagged v0.12.0-alpha.2;
they are not measured.

## Progress since the third edition

Between `{prev['sha'][:8]}` ({prev['release']}, the third edition's last measurement, {day(prev)}) and
`{last['sha'][:8]}`, main took {n_commits:,} commits and {n_fp} first-parent commits ({'all merges' if n_merges == n_fp else f'{n_merges} merges'}); commit subjects name
{n_prs} pull requests. All {len(tags_new)} release tags of the period, v0.7.0-alpha.3 to v0.12.0-alpha.1, are sampled.

| | v0.7.0-alpha.2 (third edition) | v0.8.0 | v0.10.0 | v0.12.0-alpha.1 |
|---|---:|---:|---:|---:|
| CPython test methods passing (of 5,905) | {prev['methods_pass']} | {v80['methods_pass']} | {v100['methods_pass']} | {last['methods_pass']} |
| … without the method that passes at random | {det(prev)} | {det(v80)} | {det(v100)} | {det(last)} |
| Language and builtins tests passing (of 2,445) | {prev['pass_language']} | {v80['pass_language']} | {v100['pass_language']} | {last['pass_language']} |
| Library tests passing (of 3,460) | {prev['pass_library']} | {v80['pass_library']} | {v100['pass_library']} | {last['pass_library']} |
| Methods rejected at compile time | {rej(prev):,} | {rej(v80):,} | {rej(v100):,} | {rej(last):,} |
| … whose first error is a module Pystachy does not ship (`groups.py`) | {need(GP, 'library'):,} | {need(G80, 'library'):,} | {need(G100, 'library'):,} | {need(GH, 'library'):,} |
| … whose first error is a class-model, inference or `match` feature | {need(GP, 'compile'):,} | {need(G80, 'compile'):,} | {need(G100, 'compile'):,} | {need(GH, 'compile'):,} |
| Unmodified upstream pyperformance files compiling (of 52) | {prev['upstream_compiled']} | {v80['upstream_compiled']} | {v100['upstream_compiled']} | {last['upstream_compiled']} |
| Adapted ports and microbenchmarks matching CPython (of 31) | {prev['ports_working'] + prev['micro_working']} | {v80['ports_working'] + v80['micro_working']} | {v100['ports_working'] + v100['micro_working']} | {last['ports_working'] + last['micro_working']} |
| Core ports speed index (× CPython 3.13) | {fx(ix[PREV]['core_index'])} | {fx(ix[v80['label']]['core_index'])} | {fx(ix[v100['label']]['core_index'])} | {fx(ix[HEAD]['core_index'])} |
| Microbenchmark speed index (× CPython 3.13) | {fx(ix[PREV]['micro_index'])} | {fx(ix[v80['label']]['micro_index'])} | {fx(ix[v100['label']]['micro_index'])} | {fx(ix[HEAD]['micro_index'])} |
| `pystachy build` of `bench/nbody.py` | {build(prev)} | {build(v80)} | {build(v100)} | {build(last)} |
| `bench/nbody.py` executable (bytes) | {exe(PREV):,} | {exe(v80['label']):,} | {exe(v100['label']):,} | {exe(HEAD):,} |
| Compiler lines (`pystachy.py` and `src/`) | {prev['compiler_lines']:,} | {v80['compiler_lines']:,} | {v100['compiler_lines']:,} | {last['compiler_lines']:,} |
| Runtime lines in `runtime.c` / `runtime.py` | {rt_lines(prev['sha'], 'runtime.c'):,} / {rt_lines(prev['sha'], 'runtime.py'):,} | {rt_lines(v80['sha'], 'runtime.c'):,} / {rt_lines(v80['sha'], 'runtime.py'):,} | {rt_lines(v100['sha'], 'runtime.c'):,} / {rt_lines(v100['sha'], 'runtime.py'):,} | {rt_lines(last['sha'], 'runtime.c'):,} / {rt_lines(last['sha'], 'runtime.py'):,} |
| Compiler IR at the bootstrap fixed point (lines) | {prev['compiler_ir_lines']:,} | {v80['compiler_ir_lines']:,} | {v100['compiler_ir_lines']:,} | {last['compiler_ir_lines']:,} |
| `runtime.py` IR at its fixed point (lines) | {bres(PREV)['runtime_py_ir_lines']:,} | {bres(v80['label'])['runtime_py_ir_lines']:,} | {bres(v100['label'])['runtime_py_ir_lines']:,} | {bres(HEAD)['runtime_py_ir_lines']:,} |
| Compiler executable (MB; of which DWARF line tables) | {mb(dc(PREV)['compiler_bytes'])} ({mb(dc(PREV)['compiler_debug_bytes'])}) | {mb(dc(v80['label'])['compiler_bytes'])} ({mb(dc(v80['label'])['compiler_debug_bytes'])}) | {mb(dc(v100['label'])['compiler_bytes'])} ({mb(dc(v100['label'])['compiler_debug_bytes'])}) | {mb(dc(HEAD)['compiler_bytes'])} ({mb(dc(HEAD)['compiler_debug_bytes'])}) |
| Bootstrap, rebuilt alone on the idle machine (s) | {BI[PREV]['wall_s']:.0f} | {BI[v80['label']]['wall_s']:.0f} | {BI[v100['label']]['wall_s']:.0f} | {BI[HEAD]['wall_s']:.0f} |
| Stressed self-compilation on CI, x86-64 and aarch64 (`gc-self`) | {gcs(prev['sha'])} | {gcs(v80['sha'])} | {gcs(v100['sha'])} | {gcs(last['sha'])} |

The {P['gained']} newly passing methods, with no method lost:

| Change | Pull request | Release | Methods |
|---|---|---|---:|
| Subclasses of class templates that take an iterator | #1707, #1716 | v0.7.0-alpha.3 | 2 (`test_deque`) |
| `==` falls back to the reflected method and identity | #1706 | v0.7.0-alpha.3 | 1 (`test_dataclasses`) |
| `copy()` of a `Counter` subclass (rejected for templates until alpha.3, then differed: issue #1741) | #1779 | v0.7.0 | 1 (`test_collections`) |
| `issubclass()` of builtin and exception classes | #1971 | v0.9.0-rc.2 | 2 (`test_bool`, `test_baseexception`) |
| `{RANDOM}`, which passes at random | — | — | 1 (`test_random`) |

{len(tags_new) - 3} of the {len(tags_new)} releases changed no deterministic result. The random method passes when
`randrange(10**12, -10**20, -200)` happens not to overflow 64 bits inside the shipped `random` module; it changed
state at {toggles} of the {len(NEW)} new samples and passes at {last['release']}, so totals can move by one between
neighbouring commits. Set aside, this harness reproduces every count in the project's own census
(`tests/upstream/core-sweep.md`) from v0.7.0-rc.2 to v0.11.0-rc.1{'' if census_ok else ' (NOT ALL: check)'}: {det(rel['v0.7.0-rc.2'])} methods at
v0.7.0-rc.2, {det(v70)} at v0.7.0 and v0.8.0, {det(rel['v0.9.0-rc.2'])} from v0.9.0-rc.2. The same
{last['compiled_but_differs']} methods compile and differ as at v0.7.0-alpha.2.

The surface stopped moving. In the four days before the third edition, {prev['methods_pass'] - p2['methods_pass']} methods began to pass;
in the {(int(last['date'][8:10]) + 30 - int(prev['date'][8:10]))} days since, {det(last) - det(prev)} did deterministically. The first errors of
rejected methods barely moved either: setting aside three messages that embed the checkout path, they changed
for {a3_moved[1]} methods at v0.7.0-alpha.3 and {hp[1]} at v0.11.0-alpha.2, and for {moved_small} methods in all other steps together
(`raw/progress-steps.txt`). Alpha.3's subclasses of class templates moved {mf(a3_moved, 'test_with.py')} `test_with` methods to
`contextlib`'s generator context manager and {mf(a3_moved, 'test_functools.py')} `test_functools` methods to `partial` used as a
value, and made {'one rejected method' if r2d == 1 else f'{r2d} rejected methods'} compile but differ; #1728 (templates under ordinary classes) moved all
{mf(hp, 'test_htmlparser.py')} `test_htmlparser` methods, most to the uninferred type of a field. Grouped by what removing them needs
(`raw/groups-*.txt`), the methods stopped by generic class templates fell from {gn(GP, 'inheritance from generic'):,} to
{gn(GH, 'inheritance from generic'):,}, while field and class-attribute types rose from {gn(GP, 'field'):,} to {gn(GH, 'field'):,}, empty containers from
{gn(GP, 'empty containers'):,} to {gn(GH, 'empty containers'):,} and modules or classes used as values from {gn(GP, 'modules or classes'):,} to
{gn(GH, 'modules or classes'):,}; modules that Pystachy does not ship stayed at {need(GH, 'library'):,}.

The period's work went elsewhere. Of {CS[k5]['total']:,} changed lines (`raw/change_shares.json`), benchmarks and
examples took {share(k5, 'bench/examples')} (mostly `bench/runtime_subset`), tests {share(k5, 'tests')}, tools and CI {share(k5, 'tools/CI')},
the compiler {share(k5, 'compiler')}, the runtime {share(k5, 'runtime')}, `wasm/` {share(k5, 'wasm')}, documentation {share(k5, 'docs')} and the
library {share(k5, 'library')}; from 18 to 21 November the compiler took {share(k4, 'compiler')} and the library {share(k4, 'library')}. The
release notes describe dynamic `Any` growing to sets, `match`, numeric identity across modules and an
automatic fallback (`PYSTACHY_DYNAMIC_ANY_FALLBACK`, v0.9.0-alpha.2), most of the runtime moving from C into
compiled `runtime.py` (v0.8.0-alpha.2 onward), a second complete target in WebAssembly (v0.8.0), `object`
storage without dynamic `Any` (v0.11.0-alpha.1), `typing.Protocol` (v0.11.0-alpha.3) and far fewer inference
restarts (v0.9.0). Dynamic `Any` applies only to modules that opt in, and no CPython test does; the probes
below measure what opting in would do. `object` storage and `Protocol` apply to every program, yet no method
started to pass at the releases that added them. WebAssembly is not measured here.

{SPEED}

Executables grew when `pystachy build` began to keep line tables for tracebacks (#1710, v0.7.0-alpha.3):
`bench/nbody.py` went from {exe(PREV):,} to {exe(a3['label']):,} bytes, of which {nb(a3['label'])[1]:,} are DWARF sections, and the
compiler from {mb(dc(PREV)['compiler_bytes'])} to {mb(dc(a3['label'])['compiler_bytes'])}, of which {mb(dc(a3['label'])['compiler_debug_bytes'])} DWARF
(`raw/debug-sections.json`; `PYSTACHY_DEBUG_LINES=0` leaves them out). Builds stayed cheap: `pystachy build` of
`bench/nbody.py` took {build(prev)} at v0.7.0-alpha.2 and {build(last)} at {last['release']} (pinned, medians of three after an
untimed run).

The bootstrap grew by {100 * (BI[HEAD]['wall_s'] / BI[PREV]['wall_s'] - 1):.0f}%: rebuilt one at a time on the idle machine
(`raw/bootstrap-idle.json`), it took {BI[PREV]['wall_s']:.0f} s at v0.7.0-alpha.2, {BI[v80['label']]['wall_s']:.0f} s at v0.8.0,
{BI[v100['label']]['wall_s']:.0f} s at v0.10.0 and {BI[HEAD]['wall_s']:.0f} s at {last['release']} ({BI[PREV]['cpu_s']:.0f}, {BI[v80['label']]['cpu_s']:.0f},
{BI[v100['label']]['cpu_s']:.0f} and {BI[HEAD]['cpu_s']:.0f} s of CPU; the third edition's VM took 415 s for v0.7.0-alpha.2). The compiler grew from {prev['compiler_lines']:,} to {last['compiler_lines']:,} lines
and its IR from {prev['compiler_ir_lines']:,} to {last['compiler_ir_lines']:,}, and the bootstrap now also brings `runtime.py`,
{rt_lines(prev['sha'], 'runtime.py'):,} lines then and {rt_lines(last['sha'], 'runtime.py'):,} now, to its own fixed point. Per source line the
frontend got faster: the third edition's finding, that inference restarted the whole compiler three times, is
fixed (#1714, v0.7.0-alpha.3). Each compiler compiling its own source on the idle
machine (`raw/selfcompile.json`), the native frontend took {SCR(PREV, 'native-ir')} at v0.7.0-alpha.2,
{SCR(a3['label'], 'native-ir')} at alpha.3 and {SCR(HEAD, 'native-ir')} at {last['release']}; the frontend run by CPython (the
bootstrap's first step) {SC(PREV, 'hosted-ir'):.0f}, {SC(a3['label'], 'hosted-ir'):.0f} and {SC(HEAD, 'hosted-ir'):.0f} s; the full native build {SC(PREV, 'native-build'):.0f},
{SC(a3['label'], 'native-build'):.0f} and {SC(HEAD, 'native-build'):.0f} s. On CI the GC-stressed self-compilation fell to {gcs(a3['sha'])} at alpha.3, rose to
{gcs(v100['sha'])} at v0.10.0 and came back to {gcs(last['sha'])} after #2024 (v0.11.0-alpha.2), within its 600 s bound
at a collection interval of 7,000 allocations (`raw/gcself-ci.txt`).
""")

w.append(f"""
## Relevant pull requests, documentation and issues

Issues this report filed or relied on, as of 16 December:

| Issue | Status |
|---|---|
| #1741 `Counter`/`deque` subclass `copy()` differs | Closed by #1779 (v0.7.0); the method passes from v0.7.0 on |
| #1301 `words` +22% after #667 | Open; no change in this period |
| #1303 triage and build cost per release | Open. `tests/upstream/core-sweep.md` now records the census at each release candidate (#1673, #1685, #1881), and this harness reproduces every count; build cost per release is not recorded |
| #1304 classes defined inside functions | Open; {gn(GH, 'local classes'):,} methods still stop there ({gn(GP, 'local classes'):,} at v0.7.0-alpha.2) |
| #1305 mapping, starred and class patterns | Open. #1832 (v0.8.0-alpha.2) matches sequence and dataclass patterns on dynamic `Any` subjects; #2075 (class patterns of plain classes) merged on 16 December, after this edition's last commit, and #2076 (mapping patterns of `dict` subjects) is open. {gn(GH, 'match patterns'):,} methods stop at a pattern |
| #1181 GC-stressed self-compilation | Open. #1714 (one inference attempt) and #2024 (cheaper stressed compile) keep it at {gcs(last['sha'])} on CI |
| #118 field inference | Open. Field and class-attribute types are the largest compile-time group ({gn(GH, 'field'):,} methods) |
| #1300, #1302, #706 | Closed before this edition |

Documentation: the census file states each release candidate's counts, and release notes now quote compile
cost (v0.9.0: 188 of 3,461 corpus programs restart inference, against 317 at v0.8.0, and discarded attempts take
1.3% of compile time against 9.7%) and the stressed self-compilation (#2024: 364 s against 452 s on one runner
type). No release note states a pyperformance count, a bootstrap time or an executable size.
""")

w.append(f"""
## Findings over the whole history

| | Oct 8 (first day) | Oct 20 (v0.1.0-alpha.2) | Nov 11 (v0.4.0-alpha.5) | Nov 21 (v0.7.0-alpha.2) | Dec 12 ({last['release']}) |
|---|---:|---:|---:|---:|---:|
| CPython test methods passing (of 5,905) | {first['methods_pass']} | {a2['methods_pass']} | {a5['methods_pass']} | {prev['methods_pass']} | {last['methods_pass']} |
| Language and builtins tests passing (of 2,445) | {first['pass_language']} | {a2['pass_language']} | {a5['pass_language']} | {prev['pass_language']} | {last['pass_language']} |
| Adapted pyperformance ports working (of 25) | {first['ports_working']} | {a2['ports_working']} | {a5['ports_working']} | {prev['ports_working']} | {last['ports_working']} |
| Unmodified upstream pyperformance files compiling (of 52) | {first['upstream_compiled']} | {a2['upstream_compiled']} | {a5['upstream_compiled']} | {prev['upstream_compiled']} | {last['upstream_compiled']} |
| Compiler / library / runtime lines | {' / '.join(f"{s:,}" for s in (first['compiler_lines'], first['library_lines'], first['runtime_lines']))} | {' / '.join(f"{s:,}" for s in (a2['compiler_lines'], a2['library_lines'], a2['runtime_lines']))} | {' / '.join(f"{s:,}" for s in (a5['compiler_lines'], a5['library_lines'], a5['runtime_lines']))} | {' / '.join(f"{s:,}" for s in (prev['compiler_lines'], prev['library_lines'], prev['runtime_lines']))} | {' / '.join(f"{s:,}" for s in (last['compiler_lines'], last['library_lines'], last['runtime_lines']))} |
| Compiler IR at the bootstrap fixed point (lines) | {first['compiler_ir_lines']:,} | {a2['compiler_ir_lines']:,} | {a5['compiler_ir_lines']:,} | {prev['compiler_ir_lines']:,} | {last['compiler_ir_lines']:,} |
| Microbenchmark speed index (× CPython 3.13) | {fx(ix[first['label']]['micro_index'])} | {fx(ix[a2['label']]['micro_index'])} | {fx(ix[a5['label']]['micro_index'])} | {fx(ix[PREV]['micro_index'])} | {fx(ix[HEAD]['micro_index'])} |
| Core ports speed index (× CPython 3.13) | — | {fx(ix[a2['label']]['core_index'])} | {fx(ix[a5['label']]['core_index'])} | {fx(ix[PREV]['core_index'])} | {fx(ix[HEAD]['core_index'])} |
| `pystachy build` of `bench/nbody.py` (s) | {first['aot_build_nbody_s']:.2f} | {a2['aot_build_nbody_s']:.2f} | {a5['aot_build_nbody_s']:.2f} | {prev['aot_build_nbody_s']:.2f} | {last['aot_build_nbody_s']:.2f} |

Weeks one and two added about 26 passing methods a day; weeks three to five added 26 in total. From 11 to 21
November {prev['methods_pass'] - a5['methods_pass']} more passed: bounded `match` (#1272), field inference and starred patterns, then
the `gc` module, local classes and `enum` names. From 22 November to 12 December, {det(last) - det(prev)} more did, while the
compiler grew by {last['compiler_lines'] - prev['compiler_lines']:,} lines and the runtime by {last['runtime_lines'] - prev['runtime_lines']:,}.

What blocks the rest at {last['release']}, by first error: the {rej(last):,} rejected methods need a module that
Pystachy does not ship ({need(GH, 'library'):,}), a class-model, inference or `match` feature ({need(GH, 'compile'):,}) or runtime reflection
({need(GH, 'reflect'):,}); {rej(last) - need(GH, 'library') - need(GH, 'compile') - need(GH, 'reflect'):,} are unassigned. The largest groups are other
missing modules ({gn(GH, 'other missing'):,}), field and class-attribute types ({gn(GH, 'field'):,}), builtin base classes
({gn(GH, 'builtin base'):,}), classes inside functions ({gn(GH, 'local classes'):,}), enum classes made at run time or with mixins
({gn(GH, 'enum classes made'):,}), `pickle` ({gn(GH, 'pickle'):,}) and empty containers ({gn(GH, 'empty containers'):,}). In the language and
builtins tests, dynamic-model ({last['lang_blocked_dynamic']:,}) and static-typing ({last['lang_blocked_typing']:,}) first errors make up
{100 * (last['lang_blocked_dynamic'] + last['lang_blocked_typing']) / sum(last[f'lang_blocked_{k}'] for k in KINDS):.0f}% of
{sum(last[f'lang_blocked_{k}'] for k in KINDS):,} rejections.
""")

# --- probes (raw/probes.json, written by probes.py) ----------------------------------------------------------------
PJ = json.load(open(V / "raw/probes.json"))
PQ = PJ["probes"]
pq = lambda k: PQ.get(k) or {"pass": None, "gained": [], "lost": [], "rejected": None}
ovq = pq("overlay")
ov_after = dict(map(tuple, ovq.get("library_blocked_after", [])))
ov_next = ovq.get("library_next_errors", [])
bf = lambda pairs: ", ".join(f"`{f[:-3]}` {c}" for f, c in pairs)
_fb = {(r["file"], r["test"]): r["status"] for r in json.load(open(S / f"results/methods-fallback-{HEAD}.json"))["records"]}
fb_same = sum(1 for k in pq("dynany")["gained"] if _fb[tuple(k)] == "differs")
prow = lambda name, k: (f"| {name} | {pq(k)['pass']} | +{len(pq(k)['gained'])} | −{len(pq(k)['lost'])} | "
                        f"{pq(k)['rejected']:,} |")
w.append(f"""
## Probes at the latest commit

Method by method against the shipped build at {last['release']} (`raw/probes.json`; the random method set aside):

| Probe | Pass | Gained | Lost | Rejected |
|---|---:|---:|---:|---:|
| Shipped build | {PJ['head_pass']} | | | {PJ['head_rejected']:,} |
{prow("CPython 3.13.16's pure-Python stdlib on the import path (`import_sweep.py --overlay`)", "overlay")}
{prow("Entry module opted in to dynamic `Any` (`# pystachy: dynamic-any`)", "dynany")}
{prow("Every module opted in (`PYSTACHY_OPT_IN=dynamic-any`)", "optin")}
{prow("Rejected modules opted in automatically (`PYSTACHY_DYNAMIC_ANY_FALLBACK=1`)", "fallback")}

With CPython's standard library on the import path, none of the {ovq.get('library_blocked', 0):,} methods whose first
error points at the library (a module, name, method or call that the shipped library lacks; `classify.py`) passes, as
none of 1,421 did at v0.7.0-alpha.2: {ov_after.get('rejected: library', 0):,} still stop at such an error and the rest at the CPython module's own code, most often `configparser`'s
`@cached_property` without a return annotation ({ov_next[0][1] if ov_next else 0}), a redefinition in `locale`
({ov_next[1][1] if len(ov_next) > 1 else 0}) and `numbers.Complex`, whose `__rpow__` has an unannotated parameter
({ov_next[2][1] if len(ov_next) > 2 else 0}). The same `numbers` module makes {len(ovq['lost'])} passing methods fail ({bf(ovq.get('lost_by_file', []))}),
because it replaces the shipped one.

Opting in to dynamic `Any` changes few results: the pragma on the test's own module gains {len(pq('dynany')['gained'])}
({bf(pq('dynany').get('gained_by_file', []))}) and loses {len(pq('dynany')['lost'])}, against +8 and −5 at v0.7.0-alpha.2;
opting in every module gives the same result for every method. The automatic fallback compiles
{sum(n for a, b, n in pq('fallback')['status_changes'] if a == 'compile-error' and b != 'compile-error')} rejected methods, among them the pragma's {fb_same} gains, which exit 0 and print the test's success line; but it
reports each retry on standard error, which this harness compares with CPython's, so it gains {len(pq('fallback')['gained'])} and loses
{len(pq('fallback')['lost'])}. Dynamic `Any` does not supply missing modules: with every
module opted in, {dict(map(tuple, pq('optin').get('library_blocked_after', []))).get('rejected: library', 0):,} of the {pq('optin').get('library_blocked', 0):,} library-blocked methods
still stop at a library error.
""")

old = [v for v in VO.values() if "missing" not in v]
old_bad = sum(len(v["method_differences"]) + (not v["census_same"]) + len(v["perf_correctness_differences"]) + len(v["build_differences"]) for v in old)
old_rand = sum(len(v["random_method"]) for v in old)
w.append(f"""
## What was measured

{len(samples)} commits on `main` between 7 October and 12 December 2026 (`commits.txt`): the last commit of
most days, {tags_sampled} of the {len(tags_all)} release tags (every tag after 11 November) and `71e14a88`, which separates #1519
from #1522. Each was built in its own worktree by its own `make` bootstrap (CPython 3.13.18 for stage 1,
LLVM 18.1.3) and reached its own fixed point. For this edition all {len(old)} earlier commits were rebuilt on
16 December beside the {len(NEW)} new ones; they reproduce the third edition's compiler IR, binary sizes, census,
AOT and JIT correctness and every method's status exactly ({old_bad} differences; the random method differed at
{old_rand} commits; `raw/verify-old.json`). Every workload is fixed: the inputs are frozen copies, identical for
every commit.

| Workload | Source | What counts |
|---|---|---|
| CPython test methods | `tools/cpython_test_methods.py` at `b2182a4f` extracted 9,855 unittest methods from the 144 pinned CPython 3.13.16 test files of `tests/upstream/core-methods.sha256` (all hashes verified); 5,905 complete under CPython 3.13.18 and form the denominator | The commit's `pystachy run` (JIT) prints CPython's stdout and stderr and exits the same way, as `triage` compares, including the promoting-int retry |
| Upstream pyperformance | The 52 `run_benchmark.py` files of pyperformance 1.14.0 (sdist SHA-256 `91f74393…`), runner replaced by `census_source()` | `pystachy ir` compiles the file |
| Adapted ports | The 25 ports in `bench/pyperformance` at `b2182a4f` plus the six original `bench/*.py` microbenchmarks; the set stays fixed | AOT output equals CPython's; then timed |

Method results are classified by the text of the first compiler error (`classify.py`) and regrouped by what
removing it needs (`groups.py`); no rule changed since the third edition. Only the first error of each method is
visible.

Timing ran on 16 December after every build and analysis had finished, on an otherwise idle 4-vCPU
x86-64 VM: AOT executables pinned to one CPU, each repetition running CPython 3.13.18 and all {len(samples)} commits
in an order rotated by one position, with output checked on every run (`timing.py`). Ports report pyperf's
timed region; microbenchmarks report process wall time. The performance index is the geometric mean of
per-benchmark speedups over CPython on the same source, over a fixed set: the six microbenchmarks, or the
{len(core)} ports that worked at every sample since the first one with ten working ports. `unpack_sequence` is
excluded: AOT removes its timed loop. JIT and `pystachy build` times are medians of three runs after one untimed
run per commit. This run's indices are higher than the third edition's for the {AG['commits']} commits both timed, by
{100 * AG['core_index']['mean']:.1f}% on average for the core index and {100 * AG['micro_index']['mean']:.1f}% for the microbenchmark index (at most
{100 * max(AG['core_index']['max_abs'], AG['micro_index']['max_abs']):.1f}%; `raw/edition-agreement.json`): {HOSTS}. Each session runs on a new VM; compare
speed within one edition. Pipeline
bootstrap times are single builds run beside another commit's test sweep; `raw/builds.json` keeps the earlier
editions' times for the earlier commits, since this edition rebuilt them two at a time. The idle rebuilds
compare directly.

## Files

- `export/report.pdf`: the print edition, one topic per page (`print/` builds it); `export/report.html`
  (self-contained, works offline) and `export/report.md` (renders on GitHub) keep the dashboard layout,
  with one PNG per chart in `export/images/` and every dataset as CSV and JSON in `export/data/`.
- `commits.txt`: the {len(samples)} sampled commits (label, SHA).
- `data/*.json`: the rows charted on the dashboard (`samples`, `speedups`, `history` for all
  {len(json.load(open(V / 'data/history.json'))):,} first-parent commits, `blockers_head`, `unlocks`, `census`, `changes`, `overlay_head`).
- `raw/methods_matrix.csv.gz`: one row per qualified method, one status code per commit (P pass, I pass
  with promoting ints, D compiled but differs, T timeout; rejected: L library, S syntax, Y typing,
  M dynamic, O other). `raw/methods_head_errors.csv.gz`: every method's status and first error at the
  latest commit.
- `raw/timing.json`: every timed run. `raw/builds.json`: bootstrap time, compiler and `runtime.py` IR lines,
  binary size. `raw/retime-*.json`: re-timings of the benchmarks that moved. `raw/bootstrap-idle.json`: the four
  idle-machine bootstraps. `raw/selfcompile.json`: each compiler compiling its own source.
  `raw/edition-agreement.json`: this run against the third edition's. `raw/weekly-ci.json`: the project's weekly
  performance workflow, five runs on two kinds of runner.
  `raw/gcself-ci.txt`: CI's stressed self-compilation per release.
  `raw/debug-sections.json`: executable and DWARF section sizes. `raw/verify-old.json`: the rebuilt earlier
  commits against the third edition.
- `raw/progress-prev-to-head.json`, `raw/progress-steps.txt` (`.json`): methods gained and lost since the third
  edition's last commit and between consecutive samples, with first errors that moved. `raw/groups-*.txt`:
  rejected methods grouped by what removing their first error needs, at v0.7.0-alpha.2, v0.8.0, v0.10.0 and
  {last['release']}. `raw/change_shares.json`: changed lines by area in five periods.
- `raw/methods_head_overlay.json.gz`, `raw/methods_head_dynamic_any*.json.gz`: the latest commit with CPython's
  pure-Python standard library on the path, and with the tests opted in to dynamic `Any` three ways.
- `scripts/`: the harness; `pipeline.sh` and `after_builds.sh` show the order in which it ran,
  `figures.py` prints figures the text quotes and `readme.py` writes this README.
- `page/`: the dashboard (`index.html`, `render.js`) and `export.js`, which wrote `export/`.

## Reproduce

Paths in the scripts point at the session's scratch directory; adjust `S` first.

```sh
python3.13 -I scripts/extract_qualify.py CPYTHON-3.13.16-SRC sweep/methods sweep/qualified.json -j 2
scripts/pipeline.sh commits.txt          # build, method sweep, census, AOT/JIT checks
scripts/after_builds.sh                  # latest-commit probes, timing, idle bootstraps, self-compilations
python3 scripts/git_metrics.py REPO origin/main sweep/git_metrics.json
python3 scripts/report.py commits.txt evolution.json raw/timing.json
python3 scripts/datasets.py evolution.json data
python3 scripts/changes.py data && python3 scripts/analysis.py data
python3 scripts/steps.py commits.txt 1121-1151_4998521d raw/progress-steps.txt raw/progress-steps.json
python3 scripts/readme.py . README.md
```

To redraw the charts from the committed `data/` (`export.js` reads `page/data` and d3 from
`page/node_modules`; it needs Playwright's Chromium):

```sh
cd page && ln -s ../data data && npm install d3@7.9.0 && node export.js OUTDIR
```
""")
OUT.write_text("".join(w))
print("wrote", OUT, sum(len(x) for x in w), "chars")
print("census reproduced:", census_ok, "toggles", toggles, "moved", moved_big, "small", moved_small)
